# BestTime clarification e-mail: regional launch draft — NOT SENT

Status: **draft for founder review. Do not send without founder approval.** Prepared 2026-12-31.

This draft replaces, for the Maharashtra and Bengaluru launch, the earlier draft in
`docs/backend/besttime/BESTTIME_CLARIFICATION_EMAIL.md` (which described a 14-country product). That file is left
unchanged. The questions come from `CACHING_AND_USAGE_RIGHTS.md` §4 and the gaps in `CREDIT_CONSUMPTION_MATRIX.md`.

Send from the e-mail address registered on the BestTime account. Replace every bracketed placeholder and delete any
bracketed sentence that is no longer true. The draft contains no API key, BestTime venue id or account identifier.

---

**To:** support@besttime.app
**Subject:** ROVA: commercial use, caching, retention, display and credit questions before our India launch

Hello BestTime team,

ROVA is a mobile travel app that helps people decide when to visit public destinations and find quieter nearby
alternatives. We are preparing a first launch covering a curated set of destinations in Maharashtra (Mumbai) and
Bengaluru, India: museums, shopping malls, markets, parks and gardens, beaches, monuments, heritage sites and religious
sites. [ROVA is free to download; some features may later be part of a paid subscription.] All BestTime requests are
made by our server. End users see results only inside the app, labelled "Foot traffic data: BestTime.app". We do not
resell, export or redistribute the data.

[Thank you for the free credits and the discount offer on our account.] Before launch we would be grateful for written
answers to the questions below.

**1. Commercial application use**
a) Is the use described above permitted under your terms for a commercial app, including inside any paid features or
   a paid subscription tier?
b) Does anything change if the app is listed on Google Play under a company rather than an individual?

**2. Reusing one observation across many users**
Our server fetches a venue's forecast or live reading once and shows that same result to every user who views the
venue, instead of making one request per user.
a) Is showing one fetched forecast to all our users permitted?
b) Is showing one fetched live reading to all users who view the venue during the same local clock hour permitted?

**3. Permitted caching duration**
a) How long may our server cache a venue's typical-week forecast before we must refresh it? We plan to refresh every
   14 days, with an upper limit of about 5 weeks if a refresh fails.
b) May we cache a live reading until the end of the current local hour?
c) May we keep showing the last forecast, clearly labelled with its age, while a refresh is failing or our monthly
   budget is exhausted?

**4. Forecast retention**
a) How long may we store a venue's normalised typical-week forecast after it stops being refreshed, and may it be kept
   in private encrypted database backups? Today we delete typical weeks 60 days after the last refresh.
b) May we store the BestTime venue id of a matched venue long term, to avoid repeating new forecasts, including in
   backups and after we stop using the service?

**5. Live observation retention**
How long may we store the last live reading of a venue? Today we keep only the latest reading, show it until the end of
its hour and delete it one day after it expires. We keep no history of live readings. Would keeping a dated history
of live readings for internal quality checks be permitted?

**6. Displaying derived crowd classifications**
We do not show your raw percentages alone. We convert them into labels such as "Low crowd", "Moderate crowd", "High
crowd", "Typically quiet" and "Typically busy", mark them "predicted" or "Live", and use them to suggest a better time
or a "Quieter Alternative" nearby.
a) Is displaying these derived labels permitted, with the attribution above?
b) Is comparing the derived labels of two different venues permitted, for example "usually less busy than [venue]"?
   We understand the values are relative to each venue's own peak and not visitor counts, and we label them that way.
c) Is there required attribution wording or a link? If so, where must it appear?

**7. Paid credit consumption**
During a small test on 25–26 December 2026 (UTC) we observed:
- New forecast by name and address: 2 credits when successful, 1 when the venue could not be forecast.
- Live request: 1 credit with live data and 1 when the venue was closed; apparently 0 at an open venue with no live
  data.
- A forecast request that timed out on our side after 20 seconds: 1 credit.
- A query-week request one day after the forecast: 1 query credit.
Could you confirm:
a) the credit cost of each case above, and of requests rejected with HTTP 400, 401, 403 or 429;
b) the cost of a forecast refresh by venue id (the pricing page and the documentation differ);
c) which balance (forecast or query) each endpoint uses, including live requests;
d) whether the balance endpoint (`GET /keys`) is free;
e) on Pro Venues, whether a venue that cannot be forecast uses one of the tier's venue slots;
f) which paid plans include live data, and whether unused free credits expire.

**8. Missing venue coverage**
a) Is there a way to check coverage for Mumbai, Pune and Bengaluru, or for a specific venue, without spending forecast
   credits?
b) When a venue cannot be forecast, is it likely to become available later, and how often should we retry?
c) Can you add or improve coverage for specific public venues on request?
d) For a large open place such as a beach or a 60–90 hectare park, does the forecast describe the whole place or the
   area around one point?

Thank you very much,
[Founder name]
ROVA, [company or trading name], [contact e-mail]

---

## Notes for the founder (not part of the e-mail)

| Question | Why it matters | Where it is used |
|---|---|---|
| 1 | Public terms permit commercial use inside a functional UI; a paid tier is not addressed | `CACHING_AND_USAGE_RIGHTS.md` §1 |
| 2 | The cost model's $96–$119 floor assumes one fetched reading may be shown to many users | `08-costs/BESTTIME_COST_MODEL.md`, founder question 16 |
| 3–5 | Caching and retention periods are not stated publicly (UNKNOWN) | `CACHING_AND_USAGE_RIGHTS.md` §4–5 |
| 6 | Labels quoted are the app's strings (`android/core/designsystem` `rova_ds_crowd_*`, `qn_label_quieter`). Cross-venue comparison is already a defect risk (FINDING-1004); provider permission is a separate question | `06-recommendations/CROWD_COMPARABILITY.md` |
| 7 | Credit observations are ROVA's own records from a 6-venue probe, not documented costs | `CREDIT_CONSUMPTION_MATRIX.md` |
| 8 | No launch-region venue coverage is verified | `VALIDATION_PROPOSAL_12_VENUES.md` |

Questions from the earlier draft not repeated here, to be added back if still wanted: dated historical observations,
internal comparison with ROVA's own observations and model training, and the scope of the discount coupon. The answer
to 4b decides precondition P8 of the validation plan.
