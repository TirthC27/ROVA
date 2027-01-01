/*
 * ROVA BestTime cost model (audit 2026-12-31). One set of formulas for index.html and generate.js.
 *
 * Nothing here calls any provider. Every default is either a published list price (PLANS), a value read from
 * ROVA's code (marked CODE) or an assumption the product owner should change (marked ASSUMPTION / HYPOTHESIS).
 *
 * Method (steady state, per destination i of N, Zipf popularity p_i):
 *   L_i  = lookups per day = DAU x sessions x (crowd views + QN loads x (1 + QN alternative lookups)) x p_i
 *   A live reading is shared until the end of the clock hour (CODE), so with Poisson demand spread evenly over H
 *   open hours the expected paid live calls per day are H x (1 - exp(-L_i / H)). Uneven demand across hours only
 *   lowers this, so the even spread is an upper bound.
 *   A venue with no live data is paused for 24 h after misses (CODE): about L_i / (1 + L_i) calls a day.
 *   A venue BestTime cannot serve is retried after a 30-day cooldown when asked (CODE): 1 / (30 + 1/L_i) a day.
 */
(function (root) {
  'use strict';

  const DEFAULTS = {
    // --- demand (ASSUMPTION) ---
    sessionsPerDau: 1.5,
    crowdViewsPerSession: 2,      // crowd sheet opens: fetch=demand, one destination
    qnLoadsPerSession: 1,         // Quiet Nearby demand loads (first load, reconnect, pull to refresh)
    qnAltLookups: 1.5,            // extra paid-eligible alternative lookups per Quiet Nearby run (cap 3, CODE)
    zipfAlpha: 1.0,               // destination popularity skew (higher = more concentrated)
    openHours: 12,                // hours a day in which demand happens (repository model used 08:00-20:00)
    // --- provider coverage (ASSUMPTION; no Maharashtra or Bengaluru venue has been tested, BT-001) ---
    mappedShare: 0.6,             // m: share of destinations BestTime returns a usable venue for
    liveShare: 0.3,               // lambda: share of mapped venues that return live data
    duplicateShare: 0.0,          // d: extra catalogue records that pay (and take a package slot) again
    countUnmappedSlots: true,     // whether a failed or rejected forecast uses a Pro Venues slot is undocumented
    // --- credit costs (DOCUMENTED; cRef and cNoLive conflict between sources) ---
    cNewOk: 2,
    cNewFail: 1,
    cLive: 1,
    cRef: 2,                      // forecast by venue id: pricing page 1, API table 2; ROVA reserves 2
    failureChargeRate: 0.02,      // ASSUMPTION: share of calls charged but useless (timeouts)
    // --- policy (CODE defaults) ---
    refreshDays: 14,
    refreshDaysHot: 7,
    hotRequests7d: 50,
    negativeCacheDays: 30,
    proactiveHours: 8,
    // --- strategy E and F (HYPOTHESIS) ---
    firstPartySkip: 0.2,          // sigma: live calls avoided by a validated first-party signal (none exists today)
    liveSelectivity: 0.3,         // phi: share of lookups that ask for live under forecast-first
    daysPerMonth: 30,
    // --- money (DOCUMENTED / ASSUMPTION) ---
    fxInrPerUsd: 93.64,           // FBIL reference rate for 2026-12-29 as reported (secondary source)
    fxMarkup: 0.0,                // card / bank forex markup, unknown: set your bank's figure
    gstRate: 0.18,                // may apply to an imported digital service; confirm with an accountant
    // --- ledger caps on main (CODE) ---
    capForecastDaily: 50,
    capForecastMonthly: 100,
    capTotalMonthly: 200,
  };

  /* BestTime list prices, USD before tax, https://besttime.app/subscription/pricing read 2026-12-31. */
  const PLANS = {
    basic: { name: 'Basic Usage', min: 29, perCredit: 0.04, live: false },
    proUsage: { name: 'Pro Usage', base: 99, tiers: [[10000, 0.009], [90000, 0.006], [Infinity, 0.001]], live: true },
    proVenues: {
      name: 'Pro Venues', live: true,
      // [distinct venues per calendar month, USD per month]; from the venue selector in the page source.
      tiers: [[1, 66], [50, 96], [100, 119], [500, 149], [1000, 249], [5000, 399], [20000, 999], [100000, 2999]],
    },
  };

  /* Usage patterns. dauX multiplies DAU; other keys override DEFAULTS. All ASSUMPTION. */
  const PATTERNS = {
    light: { dauX: 1, sessionsPerDau: 1, crowdViewsPerSession: 1, qnLoadsPerSession: 1 },
    typical: { dauX: 1 },
    heavy: { dauX: 1, sessionsPerDau: 3, crowdViewsPerSession: 5, qnLoadsPerSession: 1.5 },
    weekend: { dauX: 1.5 },
    festival: { dauX: 3, sessionsPerDau: 2, crowdViewsPerSession: 3, zipfAlpha: 1.3 },
    viral: { dauX: 10, sessionsPerDau: 1, crowdViewsPerSession: 1, zipfAlpha: 1.3, cold: true },
  };

  const STRATEGIES = {
    A: 'Every eligible interaction calls the provider (mapping kept, no reading reuse, no negative cache)',
    B: 'Destination-level shared cache, demand-driven',
    C: 'Scheduled refresh of every destination (weeks on schedule, live every open hour)',
    D: 'Demand-based refresh: B plus proactive live for hot venues',
    E: 'D plus a validated first-party signal that skips some live calls',
    F: 'Forecast-first: scheduled weeks, live only on selective demand',
  };

  function zipf(n, alpha) {
    const w = [];
    let s = 0;
    for (let i = 1; i <= n; i++) { const v = Math.pow(i, -alpha); w.push(v); s += v; }
    return w.map((v) => v / s);
  }

  function lookupsPerDay(p, dau) {
    return dau * p.sessionsPerDau * (p.crowdViewsPerSession + p.qnLoadsPerSession * (1 + p.qnAltLookups));
  }

  const hourly = (L, H) => H * (1 - Math.exp(-L / H));

  /* Steady-state provider calls and credits per day for one strategy. */
  function daily(p, n, dau, strategy) {
    const total = lookupsPerDay(p, dau);
    const shares = zipf(n, p.zipfAlpha);
    const m = p.mappedShare, lam = p.liveShare, H = p.openHours;
    const P = Math.min(p.proactiveHours, H);
    let liveCalls = 0, refreshCalls = 0, retryCalls = 0, hotVenues = 0;
    for (const share of shares) {
      const L = total * share;
      const cached = hourly(L, H);
      const noLive = Math.min(cached, L / (1 + L));
      const retry = 1 / (p.negativeCacheDays + 1 / L);
      const active = 1 - Math.exp(-p.refreshDays * L);   // asked at least once in a refresh period
      const hot = 7 * L >= p.hotRequests7d;
      if (strategy === 'A') {
        liveCalls += m * L;
        retryCalls += (1 - m) * L;
        continue;
      }
      if (strategy === 'C') {
        liveCalls += m * (lam * H + (1 - lam) * Math.min(1, H));
        refreshCalls += m / p.refreshDays;
        retryCalls += (1 - m) / p.negativeCacheDays;
        continue;
      }
      if (strategy === 'F') {
        liveCalls += m * lam * hourly(p.liveSelectivity * L, H) + m * (1 - lam) / p.daysPerMonth; // monthly live probe
        refreshCalls += m / p.refreshDays;
        retryCalls += (1 - m) / p.negativeCacheDays;
        continue;
      }
      // B, D, E
      let live = lam * cached + (1 - lam) * noLive;
      let refreshDays = p.refreshDays;
      if ((strategy === 'D' || strategy === 'E') && hot) {
        hotVenues += 1;
        // proactive hours are polled regardless; the other open hours stay demand-driven
        live = lam * (P + (H - P) * (1 - Math.exp(-L / H))) + (1 - lam) * noLive;
        refreshDays = p.refreshDaysHot;
      }
      if (strategy === 'E') live *= 1 - p.firstPartySkip;
      liveCalls += m * live;
      refreshCalls += m * active / refreshDays;
      retryCalls += (1 - m) * retry;
    }
    const inflate = 1 + p.failureChargeRate;
    const liveCredits = liveCalls * p.cLive * inflate;
    const refreshCredits = refreshCalls * p.cRef * inflate;
    const retryCredits = retryCalls * p.cNewFail;
    const calls = liveCalls + refreshCalls + retryCalls;
    return {
      lookups: total,
      liveCalls, refreshCalls, retryCalls, calls,
      liveCredits, refreshCredits, retryCredits,
      forecastBucketCredits: liveCredits + refreshCredits + retryCredits, // live and forecasts share it (CODE)
      credits: liveCredits + refreshCredits + retryCredits,
      hotVenues,
      // rough peak: demand in openHours, peak hour 3x the average open hour (ASSUMPTION)
      peakCallsPerMinute: (calls / H / 60) * 3,
    };
  }

  /* One-time mapping credits. Scheduled strategies map all destinations; demand strategies only asked ones. */
  function mappingCredits(p, n, dau, strategy, days) {
    const perVenue = p.cNewOk * p.mappedShare + p.cNewFail * (1 - p.mappedShare);
    const dup = 1 + p.duplicateShare;
    if (strategy === 'C' || strategy === 'F') return n * perVenue * dup;
    const total = lookupsPerDay(p, dau);
    return zipf(n, p.zipfAlpha).reduce((s, share) => s + (1 - Math.exp(-total * share * days)) * perVenue, 0) * dup;
  }

  function proUsageUsd(credits) {
    let left = credits, usd = PLANS.proUsage.base;
    for (const [size, price] of PLANS.proUsage.tiers) {
      const used = Math.min(left, size);
      usd += used * price;
      left -= used;
      if (left <= 0) break;
    }
    return usd;
  }

  const basicUsd = (credits) => Math.max(PLANS.basic.min, credits * PLANS.basic.perCredit);

  function proVenuesTier(slots) {
    return PLANS.proVenues.tiers.find(([cap]) => slots <= cap) || null;
  }

  /* Pro Venues slots used in a month by the launch destinations. */
  const venueSlots = (p, n) => Math.ceil(n * (p.countUnmappedSlots ? 1 : p.mappedShare) * (1 + p.duplicateShare));

  /* Cheapest published plan that can serve the strategy. Pro Venues covers only launch destinations. */
  function cheapest(p, n, credits, needsLive) {
    const options = [{ plan: PLANS.proUsage.name, usd: proUsageUsd(credits) }];
    const tier = proVenuesTier(venueSlots(p, n));
    if (tier) options.push({ plan: `Pro Venues ${tier[0]}`, usd: tier[1] });
    if (!needsLive) options.push({ plan: PLANS.basic.name, usd: basicUsd(credits) });
    options.sort((a, b) => a.usd - b.usd);
    return options[0];
  }

  const inr = (p, usd, withGst) => usd * p.fxInrPerUsd * (1 + p.fxMarkup) * (withGst ? 1 + p.gstRate : 1);

  function scenario(overrides, n, dau, strategy, patternName = 'typical') {
    const pat = PATTERNS[patternName];
    const p = Object.assign({}, DEFAULTS, pat, overrides || {});
    const effDau = dau * pat.dauX;
    const d = daily(p, n, effDau, strategy);
    const monthly = d.credits * p.daysPerMonth;
    const forecastMonthly = d.forecastBucketCredits * p.daysPerMonth;
    const monthOne = monthly + mappingCredits(p, n, effDau, strategy, p.daysPerMonth);
    const coldDay = d.credits + mappingCredits(p, n, effDau, strategy, 1);
    const needsLive = !(strategy === 'F' && p.liveSelectivity === 0);
    const tier = proVenuesTier(venueSlots(p, n));
    const best = cheapest(p, n, monthly, needsLive);
    return {
      pattern: patternName, dau, effectiveDau: effDau, destinations: n, strategy,
      lookupsPerDay: d.lookups,
      dailyRequests: d.calls,
      dailyCredits: d.credits,
      monthlyCredits: monthly,
      monthOneCredits: monthOne,
      coldDayCredits: coldDay,
      peakCallsPerMinute: d.peakCallsPerMinute,
      hotVenues: d.hotVenues,
      proUsageUsd: proUsageUsd(monthly),
      proVenuesUsd: tier ? tier[1] : null,
      proVenuesTier: tier ? tier[0] : null,
      bestPlan: best.plan,
      bestUsd: best.usd,
      bestInrExGst: inr(p, best.usd, false),
      bestInrInclGst: inr(p, best.usd, true),
      proUsageInrExGst: inr(p, proUsageUsd(monthly), false),
      costPerDauInr: inr(p, best.usd, false) / effDau,
      costPerDestinationInr: inr(p, best.usd, false) / n,
      overDailyCap: (pat.cold ? coldDay : d.credits) > p.capForecastDaily,
      overMonthlyCap: forecastMonthly > p.capForecastMonthly || monthly > p.capTotalMonthly,
    };
  }

  /* What a monthly external-API budget in INR can buy. */
  function budget(overrides, budgetInr, withGst) {
    const p = Object.assign({}, DEFAULTS, overrides || {});
    const usd = budgetInr / (p.fxInrPerUsd * (1 + p.fxMarkup) * (withGst ? 1 + p.gstRate : 1));
    const basicCredits = usd >= PLANS.basic.min ? Math.floor(usd / PLANS.basic.perCredit) : 0;
    let proUsageCredits = 0;
    if (usd >= PLANS.proUsage.base) {
      let money = usd - PLANS.proUsage.base;
      for (const [size, price] of PLANS.proUsage.tiers) {
        const c = Math.min(size, money / price);
        proUsageCredits += c;
        money -= c * price;
        if (money <= 1e-9) break;
      }
    }
    const affordable = PLANS.proVenues.tiers.filter(([, price]) => price <= usd);
    // Forecast-only footprint on Basic: every destination refreshed every refreshDays.
    const perDest = p.mappedShare * p.cRef * (p.daysPerMonth / p.refreshDays) * (1 + p.failureChargeRate)
      + (1 - p.mappedShare) * p.cNewFail * (p.daysPerMonth / p.negativeCacheDays);
    return {
      budgetInr, withGst, usd,
      basicCredits,
      basicForecastOnlyDestinations: Math.floor(basicCredits / perDest),
      proUsageCredits: Math.floor(proUsageCredits),
      proVenuesMaxVenues: affordable.length ? affordable[affordable.length - 1][0] : 0,
    };
  }

  const api = { DEFAULTS, PLANS, PATTERNS, STRATEGIES, zipf, lookupsPerDay, daily, mappingCredits, proUsageUsd,
    basicUsd, proVenuesTier, venueSlots, cheapest, scenario, budget, inr };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.RovaCost = api;
})(typeof window !== 'undefined' ? window : globalThis);
