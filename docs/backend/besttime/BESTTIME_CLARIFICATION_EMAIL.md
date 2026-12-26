# BestTime clarification e-mail: final draft for founder review (NOT SENT)

Send from the e-mail address of the BestTime account. Replace the bracketed placeholders. Nothing in this draft
reveals API keys or venue ids.

---

**To:** support@besttime.app
**Subject:** ROVA: questions on live data, credit billing, caching, retention and attribution

Hello BestTime team,

Thank you for the 10,000 forecast credits, the 10,000 query credits and the 50 % discount offer. ROVA is a travel app
that helps travellers find quieter times and quieter alternatives at public destinations such as beaches, museums,
parks and historic sites, in 14 countries. All API requests are made by our server. End users see the results only
inside the app, labelled "Foot traffic data: BestTime.app". We do not resell or redistribute the data.

Before launch we would be grateful for written answers to these questions.

**1. Live data**
a) Is live data included while we use the free credits? Our account returns live data today.
b) Which paid plans include live data afterwards? The pricing page says Basic Usage does not.
c) Do the free credits expire?

**2. Credit billing**
During a small test on 25-26 December (UTC) our balance changed as follows:
- New forecast by name and address: 2 credits when successful, 1 when the venue could not be forecast.
- Live request: 1 credit when live data was returned, and 1 credit when the venue was closed.
- Live request at an open venue that had no live data: apparently 0 credits.
- One forecast request that timed out on our side after 20 seconds: 1 credit.
- Query week (`/forecasts/week`) one day after the forecast was created: 1 query credit.

Live requests were deducted from the forecast credits, not the query credits.
Could you confirm:
a) the cost of each case above;
b) the cost of a forecast refresh by `venue_id` (the pricing page says 1 credit, the documentation table 2);
c) whether a query week within one day of a forecast should be free, as the documentation says;
d) which credit balance (forecast or query) each endpoint uses, including live?

**3. Caching**
a) May our server cache a venue's typical week and show it to all our users for up to 14 days (at most about
5 weeks) before we refresh it?
b) May we cache a live reading until the end of the current local hour and show it to every user who asks about
that venue during that hour?

**4. Retention**
How long may we keep the following?
- the normalized typical week of a venue;
- the last live reading;
- the BestTime venue id of a matched venue.
Today we overwrite data in place, keep no history, delete live readings one day after they expire and delete
typical weeks 60 days after the last refresh.

**5. Historical data**
Do you offer dated historical observations for a venue, for example the last one or two years, or only the
typical-week forecast and live data? If you do, please tell us the date ranges, how to access them (API or
export), the price, and the storage rights.

**6. Attribution**
Is attribution required? If so, what wording and link should we show? We currently display
"Foot traffic data: BestTime.app".

**7. Internal analysis**
a) May we compare cached BestTime data with ROVA's own future anonymous crowd observations, internally and only to
evaluate quality (no redistribution, no resale, no standalone dataset)?
b) Is training our own forecasting models on BestTime data permitted? If so, under what conditions?

**8. Venue ids**
May we store BestTime venue ids long term to avoid repeating forecasts, including in private backups? May we keep
them if we later stop using the service?

**9. Discount**
Does the 50 % coupon apply to the monthly base fee, to usage credits, or to both? Is it valid on Pro Usage?

Thank you very much,
[Founder name]
ROVA, [contact e-mail]
