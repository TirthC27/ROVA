# Draft e-mail to BestTime (NOT SENT, founder to review and send)

**To:** support@besttime.app
**Subject:** ROVA travel app: questions on live data, credits, caching, retention and attribution

Hello BestTime team,

Thank you for the 10,000 forecast and 10,000 query credits and the 50 % discount offer. We are integrating BestTime
into ROVA, a travel app that helps travellers find quieter times and alternatives at public destinations (beaches,
museums, parks, historic sites) in 14 countries. All requests are server-side; end users see the data inside the app.
Before launch we would like written confirmation of the following:

1. **Live data entitlement.** Live calls currently work on our account. Is live included while we use the free
   credits, and on which paid plans afterwards? The pricing page says Basic Usage does not include live.
2. **Exact credit costs.** We observed: new forecast by name and address 2 credits (1 when the venue cannot be
   forecast), live 1 credit (also when the venue is closed or has no live data), query week 1 query credit even
   within one day of a forecast. Please confirm these, the cost of a forecast refresh by `venue_id` (the pricing page
   says 1, the documentation table 2), and which bucket (forecast or query) each operation uses. Does the discount
   apply to the base fee, to usage credits, or both?
3. **Caching.** May we cache a venue's typical week on our servers and show it to all our users for 14 days (up to
   about 5 weeks before a refresh)? May we cache a live reading for the rest of the current clock hour and show it
   to all users requesting that venue?
4. **Retention.** How long may we keep the normalized typical week, the last live reading and the BestTime venue id
   of a matched venue? We currently overwrite data in place, clear live readings after one day and typical weeks
   after 60 days without a refresh, and keep no history.
5. **Historical data.** Do you offer dated historical observations (for example the last one or two years) for a
   venue, or only typical-week forecasts? If available: date ranges, endpoint or export, price, and storage rights.
6. **Attribution.** Is attribution required, and with what wording or link? We currently show
   "Foot traffic data: BestTime.app".
7. **Internal analysis.** May we use cached BestTime data internally to compare with ROVA's own future anonymous
   crowd observations (quality evaluation only; no redistribution, no resale, no standalone dataset)? Would training
   ROVA's own models on it be permitted, and if so under which conditions?
8. **Venue ids.** May we store BestTime venue ids long term to avoid repeated forecasts, and keep them after we stop
   using the service?

Thank you,
[Founder name], ROVA
