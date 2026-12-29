# IPN Connect build pipeline

Everything IPN Connect adds to Find Your Pathway is rebuilt by one command, from anywhere:

```
python3 library/kb/tools/build_connect.py           # build
python3 library/kb/tools/build_connect.py --check   # build, then run every check
```

`--check` runs the knowledge-base tests, the validator, the Python/JavaScript engine parity check (1,848 cases), a syntax check of every script in the built page, and a second build that must produce identical files.

## The five parts of IPN Connect

| Part | Runs how | Where it lives |
|---|---|---|
| Career routes | Automated, recheck cycles in `recheck.json` | `records/**` (roles, routes, requirements, project types) |
| Organizations doing this work | Automated, recheck cycles | `records/**/organizations.json`, `records/**/opportunity-organizations.json` |
| Recently posted jobs | Automated feed (on hold: direct Work in Psychedelics partnership under discussion) | `explorer/data/listings-source.json`, `src: posted` |
| IPN live projects | Human in the loop: a person approves each | `explorer/data/listings-source.json`, `src: ipn` |
| IPN Labs Fellowship | Human in the loop | `explorer/data/listings-source.json`, `src: fellowship` |

## Steps, in order

| Step | Script | Reads | Writes |
|---|---|---|---|
| 1. Project types | `connect/project_types.py` | requirements, routes | `records/world/project-types.json` |
| 2. Organizations | `connect/organizations.py` | the lists in the script | `records/<place>/opportunity-organizations.json`; `offers` and `serves` on existing organizations |
| 3. Tag offers | `connect/tag_offers.py` | organizations | `offers` on research centers, clinics, drug developers (not on ones that serve other countries) |
| 4. House format | `validate_kb.py --write-format` | every record file | every record file, formatted |
| 5. Feed | `connect/feed.py` | `explorer/data/listings-source.json` | `explorer/listings.json` |
| 6. Projects wanted | `connect/wanted.py` | records, feed | `explorer/wanted.json`, `PROJECTS-WANTED.md` |
| 7. Samples | `connect/samples.py` | records | `samples/*.md`, the six sample breakdowns |
| 8. Explorer | `explorer/src/build.py` | records, `explorer/src/*` | `explorer/engine.json`, `explorer/kb.json`, `explorer/index.html` |

Edit the sources (`records`, the lists in `organizations.py`, `listings-source.json`, `explorer/src/*`), never the built files.

## Adding things

- **A listing** (IPN live project, Fellowship cohort, posted job): `connect/intake.py`. It checks the listing standard and Find Your Pathway tags, adds it for review, and rebuilds the feed. The `ipn-connect-listing-intake` skill (`library/kb/skills/`) walks Claude or a person through turning a pasted posting into a listing.
- **An organization**: add a tuple to the right list in `connect/organizations.py` (`US_ORGS`, `WORLD_ORGS` or `PRACTICUM_SITES`), with its own page as the source, the project types it `offers`, and `serves` if it takes people from other countries. Then run the build.
- **A project type**: add it to `PT` in `connect/project_types.py` with the requirements it satisfies. Place-specific licensing hours, residencies and practicums join a type by rule.

## Key fields

- `projecttype.satisfies`: requirements the experience counts toward. `supplies`: which part of IPN Connect can provide it (`organization`, `posted`, `project`, `fellowship`, `school`, `self`).
- `organization.offers`: project types it supplies. An organization goes on every route step that needs one of them.
- `organization.serves`: places beyond its own it takes people from (`place:world`, `place:eu`, countries). It shows there after local organizations, marked as based elsewhere, only when it fits the role or offers what a step needs.
- `organization.practicumFor`: for practicum and shadowing sites, the student programs it takes.
- Listing `projectTypes`: the experience it gives; it puts the listing on the matching route steps.

## Support beside the route (December 22, 2026)

Four record types sit beside a route rather than in it, and the engine returns them as `funding`, `ipn`,
`practice` and `outlook` (Python and JavaScript, checked by the parity run):

- `funding`: grants, fellowships, loan repayment and forgiveness, traineeship grants. `levels` or `stepKinds`
  put it on the steps it pays for; without them it applies to the whole route. Filtered by role or field and place.
- `program`: IPN programs (support, not placement; members make their own applications). `status` is live,
  pilot or planned. `stepKinds` or `projectTypes` attach it to steps.
- `practice`: what to know before working on your own (scope, business, insurance, records, telehealth).
  `licensed` limits it to licensed or unlicensed roles.
- `signal`: a dated development for a field (30-day recheck).

Roles carry `outlook` (whether psychedelic work in the role is established, emerging or awaiting approval,
plus projected US growth from the Bureau of Labor Statistics with its source) and `interests` (12 values) for
exploring without choosing a field. The route page saves routes in the browser only (`fyp-saved`).

## Funding watch and review queue

`python3 library/kb/tools/connect/funding_watch.py check` reads each funding record's own page (it needs network
access, so it runs on a machine or scheduled job that has it, not inside the build) and compares it with the record
and with the last approved snapshot. A page that will not load, an amount the record states that no longer appears,
or changed amounts, dates or percentages open an item in `library/kb/review/funding-queue.json`, listed for people in
`library/kb/review/FUNDING-REVIEW.md`. A changed PDF is flagged by its hash. `approve ITEM` accepts the page as it
stands (fix the record first if needed), dates the record as checked and takes the page as the new baseline;
`hold ITEM` hides the record from members until it is fixed. `draft FILE` adds funding found by research as a held
record with a review item, so nothing reaches members unreviewed. Rebuild after approving or holding. Suggested
schedule: monthly, run by Systems & Automation, reviewed by the funding coordinator.
