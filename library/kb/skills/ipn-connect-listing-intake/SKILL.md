---
name: ipn-connect-listing-intake
description: Turn a pasted opportunity (an IPN live project, an IPN Labs Fellowship cohort or a job posting) into an IPN Connect listing, check it against the listing standard, and add it to Find Your Pathway's feed.
---

# IPN Connect listing intake

Use this when someone pastes or forwards an opportunity for IPN Connect's Open projects board: a project from a U-PEP faculty member, an investigator or an IPN team; a Fellowship cohort; or a job posting.

## Steps

1. **Pick the part of IPN Connect.** An IPN live project (`--template project`), the IPN Labs Fellowship (`--template fellowship`) or a posted job (`--template job`). Print the template:
   `python3 library/kb/tools/connect/intake.py --template project`
2. **Fill it from the posting only.** Copy what the posting says; never invent hours, pay, supervisors, dates or ethics status. Leave a field empty when the posting doesn't say, and list what's missing for the person who sent it.
   - `roles`: Find Your Pathway role ids that fit (`role:world:<slug>`). Search `library/kb/records/world/roles.json` by name.
   - `projectTypes`: the kind of experience it gives (`projecttype:world:<slug>`), from `library/kb/records/world/project-types.json`. This is what puts the listing on the route steps that need it.
   - `place`: a place id (`us-nj`, `gb`, `ca-on`) for in-person or hybrid; `mode: remote` with `remoteIn` (a country id) or none for anywhere.
   - `stage`: Pathway Seeker, Emerging Specialist, Specialist or Leader.
   - `ethics`: `approved`, `pending` or `na`.
   - Dates as `YYYY-MM-DD`.
3. **Check without changing anything:**
   `python3 library/kb/tools/connect/intake.py listing.json --dry-run`
   Fix every "fix:" line (unknown role, place or type). Report "held:" lines to the person: the listing will be added for review, but it won't go live until they are fixed.
4. **Add it:** `python3 library/kb/tools/connect/intake.py listing.json`. It gets the next id (p, f or j), status `review` if anything is held, and the feed is rebuilt.
5. **Rebuild the page and checks:** `python3 library/kb/tools/build_connect.py --check`.
6. **Tell the person** the listing id, which route steps it now shows on, anything held and what they need to supply. A coordinator approves it by setting `"review": "approved"`.

## Rules

- A person approves every IPN live project before it goes live; the intake never approves.
- Unpaid work is capped at 10 hours a week and must give something back (credit, a letter, authorship).
- Clinical contact needs a licensed supervisor.
- Pay figures stay out (Find Your Pathway keeps salary data out); "paid" or a stipend note is fine.
- To close a listing: `python3 library/kb/tools/connect/intake.py --close p17`.
- Don't post or send anything outside the repo; adding a listing changes only `explorer/data/listings-source.json` and the built feed.
