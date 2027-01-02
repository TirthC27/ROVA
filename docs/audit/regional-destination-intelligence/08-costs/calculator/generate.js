#!/usr/bin/env node
/*
 * Regenerate the CSVs in 08-costs/ from cost_model.js.
 *   node generate.js                       # defaults
 *   node generate.js overrides.json        # e.g. {"mappedShare": 0.8, "gstRate": 0, "fxInrPerUsd": 95}
 * No network access, no provider call.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const M = require('./cost_model.js');

const overrides = process.argv[2] ? JSON.parse(fs.readFileSync(process.argv[2], 'utf8')) : {};
const P = Object.assign({}, M.DEFAULTS, overrides);
const out = path.join(__dirname, '..');

const csvCell = (v) => {
  if (v === null || v === undefined) return '';
  const s = String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};
const write = (name, header, rows) => {
  fs.writeFileSync(path.join(out, name), [header, ...rows].map((r) => r.map(csvCell).join(',')).join('\n') + '\n');
  console.log(name, rows.length, 'rows');
};
const r1 = (x) => (x === null ? null : Math.round(x * 10) / 10);
const r0 = (x) => (x === null ? null : Math.round(x));
const r2 = (x) => Math.round(x * 100) / 100;

const COLS = [
  ['pattern', (s) => s.pattern],
  ['dau', (s) => s.dau],
  ['effective_dau', (s) => r0(s.effectiveDau)],
  ['destinations', (s) => s.destinations],
  ['zipf_alpha', (s) => s.alpha],
  ['strategy', (s) => s.strategy],
  ['lookups_per_day', (s) => r0(s.lookupsPerDay)],
  ['provider_requests_per_day', (s) => r1(s.dailyRequests)],
  ['credits_per_day', (s) => r1(s.dailyCredits)],
  ['credits_per_month_steady', (s) => r0(s.monthlyCredits)],
  ['credits_month_one', (s) => r0(s.monthOneCredits)],
  ['credits_cold_first_day', (s) => r0(s.coldDayCredits)],
  ['peak_requests_per_minute', (s) => r2(s.peakCallsPerMinute)],
  ['pro_usage_usd', (s) => r0(s.proUsageUsd)],
  ['pro_venues_tier', (s) => s.proVenuesTier],
  ['pro_venues_usd', (s) => s.proVenuesUsd],
  ['cheapest_plan', (s) => s.bestPlan],
  ['cheapest_usd', (s) => r0(s.bestUsd)],
  ['cheapest_inr_ex_gst', (s) => r0(s.bestInrExGst)],
  ['cheapest_inr_incl_gst', (s) => r0(s.bestInrInclGst)],
  ['cheapest_inr_per_dau_ex_gst', (s) => r2(s.costPerDauInr)],
  ['cheapest_inr_per_destination_ex_gst', (s) => r1(s.costPerDestinationInr)],
  ['over_current_daily_cap', (s) => (s.overDailyCap ? 'yes' : 'no')],
  ['over_current_monthly_cap', (s) => (s.overMonthlyCap ? 'yes' : 'no')],
];
const header = COLS.map((c) => c[0]);
const row = (s) => COLS.map((c) => c[1](s));
const run = (n, dau, strat, pattern, extra) => {
  const o = Object.assign({}, overrides, extra || {});
  const s = M.scenario(o, n, dau, strat, pattern);
  s.alpha = Object.assign({}, M.DEFAULTS, M.PATTERNS[pattern], o).zipfAlpha;
  return s;
};

const DAUS = [10, 50, 100, 500, 1000, 5000, 10000];
const DESTS = [25, 50, 54, 100, 113, 250, 500, 1000];
const STRATS = Object.keys(M.STRATEGIES);
const PATTERNS = Object.keys(M.PATTERNS);

// DAU scenarios: recommended launch footprint A (54) and footprint B (113), every pattern and strategy.
const dauRows = [];
for (const n of [54, 113]) for (const pat of PATTERNS) for (const dau of DAUS) for (const s of STRATS) {
  dauRows.push(row(run(n, dau, s, pat)));
}
write('DAU_SCENARIOS.csv', header, dauRows);

// Destination scenarios: typical usage, three concentration levels.
const destRows = [];
for (const alpha of [0.5, 1.0, 1.3]) for (const n of DESTS) for (const dau of [100, 1000, 10000]) for (const s of STRATS) {
  destRows.push(row(run(n, dau, s, 'typical', { zipfAlpha: alpha })));
}
write('DESTINATION_SCENARIOS.csv', header, destRows);

// Model file: parameters, prices, budgets and coverage sensitivities.
const model = [];
const add = (section, key, value, unit, cls, source) => model.push([section, key, value, unit, cls, source]);
const META = {
  sessionsPerDau: ['sessions/DAU/day', 'ASSUMPTION', ''], crowdViewsPerSession: ['per session', 'ASSUMPTION', ''],
  qnLoadsPerSession: ['per session', 'ASSUMPTION', 'QuietNearbyViewModel.kt:163-196'], qnAltLookups: ['per QN run', 'ASSUMPTION', 'service.py:1058-1082 (cap 3)'],
  zipfAlpha: ['exponent', 'HYPOTHESIS', ''], openHours: ['h/day', 'ASSUMPTION', 'COST_RESULTS_SPRINT4 workload 08:00-20:00'],
  mappedShare: ['share', 'ASSUMPTION', 'repository model 0.6; BT-001'], liveShare: ['share', 'ASSUMPTION', 'repository model 0.3; India 0 of 2'],
  duplicateShare: ['share', 'ASSUMPTION', 'BT-003'], cNewOk: ['credits', 'DOCUMENTED', 'pricing page and API reference'],
  cNewFail: ['credits', 'DOCUMENTED', 'API reference'], cLive: ['credits', 'DOCUMENTED', 'pricing page'],
  cRef: ['credits', 'REQUIRES AUTHORISED PROVIDER VALIDATION', 'pricing page 1 vs API reference 2'], failureChargeRate: ['share', 'ASSUMPTION', ''],
  refreshDays: ['days', 'STATICALLY VERIFIED', 'config.py:115'], refreshDaysHot: ['days', 'STATICALLY VERIFIED', 'config.py:116'],
  hotRequests7d: ['requests/7d', 'STATICALLY VERIFIED', 'config.py:117'], negativeCacheDays: ['days', 'STATICALLY VERIFIED', 'config.py:122'],
  proactiveHours: ['h/day', 'STATICALLY VERIFIED', 'config.py:144'], firstPartySkip: ['share', 'HYPOTHESIS', 'no validated signal exists (CI-01)'],
  countUnmappedSlots: ['boolean', 'REQUIRES AUTHORISED PROVIDER VALIDATION', 'Pro Venues slot counting undocumented'],
  liveSelectivity: ['share', 'HYPOTHESIS', ''], daysPerMonth: ['days', 'ASSUMPTION', ''],
  fxInrPerUsd: ['INR/USD', 'DOCUMENTED (secondary)', 'FBIL 2026-12-29 as reported'], fxMarkup: ['share', 'UNAVAILABLE', 'set bank markup'],
  gstRate: ['share', 'REQUIRES CONFIRMATION', 'may apply'], capForecastDaily: ['credits', 'STATICALLY VERIFIED', 'config.py:129'],
  capForecastMonthly: ['credits', 'STATICALLY VERIFIED', 'config.py:130'], capTotalMonthly: ['credits', 'STATICALLY VERIFIED', 'config.py:133'],
};
for (const k of Object.keys(M.DEFAULTS)) add('parameter', k, P[k], ...META[k]);
add('price', 'basic_usd_month_minimum', 29, 'USD', 'DOCUMENTED', 'besttime.app/subscription/pricing 2026-12-31');
add('price', 'basic_usd_per_credit', 0.04, 'USD', 'DOCUMENTED', 'same; no live data');
add('price', 'pro_usage_base_usd', 99, 'USD/month', 'DOCUMENTED', 'same');
add('price', 'pro_usage_usd_per_credit_first_10k', 0.009, 'USD', 'DOCUMENTED', 'same');
add('price', 'pro_usage_usd_per_credit_10k_100k', 0.006, 'USD', 'DOCUMENTED', 'same');
add('price', 'pro_usage_usd_per_credit_over_100k', 0.001, 'USD', 'DOCUMENTED', 'same');
for (const [cap, usd] of M.PLANS.proVenues.tiers) {
  add('price', `pro_venues_${cap}_venues_usd`, usd, 'USD/month', 'DOCUMENTED', 'venue selector in pricing page source, 2026-12-31');
}
for (const b of [0, 1000, 2500, 5000, 10000, 25000]) {
  for (const gst of [false, true]) {
    const x = M.budget(overrides, b, gst);
    const tag = `inr_${b}_${gst ? 'incl_gst' : 'ex_gst'}`;
    add('budget', `${tag}_usd`, r2(x.usd), 'USD', 'ESTIMATED', 'fx above');
    add('budget', `${tag}_basic_credits_no_live`, x.basicCredits, 'credits/month', 'ESTIMATED', '');
    add('budget', `${tag}_basic_forecast_only_destinations`, x.basicForecastOnlyDestinations, 'destinations', 'ESTIMATED', '');
    add('budget', `${tag}_pro_usage_credits`, x.proUsageCredits, 'credits/month', 'ESTIMATED', '');
    add('budget', `${tag}_pro_venues_max_venues`, x.proVenuesMaxVenues, 'venues/month', 'ESTIMATED', '');
  }
}
// Coverage and price-conflict sensitivities at footprint A, typical usage.
for (const [label, o] of [['base', {}], ['mapped_0.3', { mappedShare: 0.3 }], ['mapped_0.9', { mappedShare: 0.9 }],
  ['live_0.0', { liveShare: 0 }], ['live_0.6', { liveShare: 0.6 }], ['cRef_1', { cRef: 1 }],
  ['failures_0.05', { failureChargeRate: 0.05 }], ['open_hours_16', { openHours: 16 }],
  ['negative_cache_1_day', { negativeCacheDays: 1 }], ['slots_mapped_only', { countUnmappedSlots: false }], ['qn_alt_0', { qnAltLookups: 0 }]]) {
  for (const dau of [100, 1000, 10000]) for (const s of ['B', 'F']) {
    const x = M.scenario(Object.assign({}, overrides, o), 54, dau, s, 'typical');
    add('sensitivity', `${label}|dau_${dau}|${s}|credits_month`, r0(x.monthlyCredits), 'credits', 'ESTIMATED', 'N=54');
    add('sensitivity', `${label}|dau_${dau}|${s}|cheapest_usd`, r0(x.bestUsd), 'USD', 'ESTIMATED', `N=54; ${x.bestPlan}`);
  }
}
write('BESTTIME_COST_MODEL.csv', ['section', 'key', 'value', 'unit', 'evidence_class', 'source_or_note'], model);
