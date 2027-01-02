# Publication notes

Published 2026-12-31 on branch `docs/regional-destination-intelligence`, created from `main` at `63bcb0e` with one
commit. The working branch `audit/regional-destination-intelligence` (commits `22f5316` to `107a341`) is not published
and stays local, because its earlier commits contain names of private homes.

## 1. Founder decisions recorded on 2026-12-31

| Area | Decision |
|---|---|
| Audit status | Accepted as a **planning baseline** |
| Launch geography | Maharashtra and Bengaluru remain the initial launch geography |
| Destination list | The 54 wave A destinations are **provisional validation candidates**. The list is not final |
| Catalogue | The recovered private catalogue (`rova_catalogue_2026-12-26.dump`, release `catalogue-2026-12-26` of the private repository `TirthC27/ROVA-DEV-DATA`) is the authoritative existing catalogue input. It was not modified and is not included here |
| BestTime validation | **Not executed.** Final 12-venue proposal: `03-besttime/VALIDATION_PROPOSAL_12_VENUES.md` |
| BestTime e-mail | **Not sent.** Draft: `03-besttime/PROVIDER_CLARIFICATION_EMAIL_DRAFT.md` |
| Background location | **Not removed.** Dependency map for a later decision: `13-handoffs/LOCATION_INTELLIGENCE_HANDOFF.md` |

Where other documents in this tree say "launch 54 destinations" or "remove background location", read them as
recommendations awaiting these decisions, not as approved plans.

## 2. Privacy changes made for publication

The reviewed final documents were copied unchanged except for the following.

| Change | Files | Reason |
|---|---|---|
| Reduced to shortlisted records: 163 of 5,491 rows | `01-catalogue/EXISTING_DESTINATION_INVENTORY.csv` | The full inventory is a per-record export of the private catalogue and includes residential and non-visitor records found only by word scan |
| Reduced to shortlisted records: 184 of 5,512 rows | `07-enrichment/ENRICHMENT_REQUIREMENTS.csv` | Same reason |
| 14 OSM references of records withheld as private residences replaced by `[withheld-residence-NN]` | 01-catalogue, 06-recommendations, 10-experience, 11-review | An OSM reference resolves publicly to the record's coordinates |
| 8 OSM references of named residential buildings and close calls discussed in review J-33 replaced by `[withheld-residential-building-NN]` | 11-review, `UNRESOLVED_DECISIONS.md` | Same reason; review text describes them as possible homes |
| Notes on branch history and on the trimmed CSVs | `README.md`, `EXECUTIVE_SUMMARY.md`, `AUDIT_LIMITATIONS.md`, `UNRESOLVED_DECISIONS.md`, `01-catalogue/DATA_COMPLETENESS_REPORT.md`, `07-enrichment/DESTINATION_CONTENT_REQUIREMENTS.md` | Keep the documents accurate about what is published |

All counts in the reports (for example 4,231 Maharashtra and 1,130 Bengaluru records, 14 withheld names) were computed
on the full data and are unchanged. The full CSVs and the mapping from redaction tokens to references are kept only in
the local, unpublished workspace.

Checks run on the outgoing tree before commit (results are counts only; no value was printed):

| Check | Result |
|---|---|
| Names of the 14 withheld residences and 8 residential buildings, case-insensitive | 0 |
| Their catalogue ids, OSM references and bare OSM numbers | 0 |
| Their coordinates at 3 to 6 decimals on the same line | 0 |
| Values of credential environment variables (8 or more characters) | 0 |
| Private key, GitHub token, AWS key, BestTime key, bearer token and database URL patterns | 0 |
| E-mail addresses | 0 outside the provider support address in the e-mail draft |
| Database, dump or binary files | 0 |
| Files outside `docs/audit/regional-destination-intelligence/` | 0 |

## 3. Documents added after the review

These were written after review round 3 and were **not** reviewed by the independent reviewer:

* `03-besttime/VALIDATION_PROPOSAL_12_VENUES.md`
* `03-besttime/PROVIDER_CLARIFICATION_EMAIL_DRAFT.md`
* `13-handoffs/LOCATION_INTELLIGENCE_HANDOFF.md`
* this file

## 4. Outstanding decisions

| # | Decision | Owner |
|---|---|---|
| 1 | Approve or change the 12-venue sample and the 36-credit cap (validation P1, P2) | Founder |
| 2 | Keep or destroy BestTime venue ids produced by the validation (P8) | Founder |
| 3 | Send the clarification e-mail, after filling its placeholders | Founder |
| 4 | Keep, remove or make foreground-only the background location feature | Founder |
| 5 | Final launch destination list, replacing the provisional 54 | Founder |
| 6 | Monthly external API budget and BestTime plan, after the validation | Founder |
| 7 | D1 to D5 in `UNRESOLVED_DECISIONS.md` (schema change before seeding; temple likelihood; coastal and excursion radii; background-location severity; park-dominated lists) | Founder and integration owner |
| 8 | Whether a curated destination list exists outside GitHub | Founder |
