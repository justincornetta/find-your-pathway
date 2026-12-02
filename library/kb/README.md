# Knowledge base for the Pathway Breakdown Engine

Step 1 of the buildout plan in the concept doc *Find Your Pathway: Pathway Breakdown Engine (Concept & Buildout Plan)*. This folder holds the data structure only. The reference cases (New Jersey, then Oregon or Colorado) are Step 2 and are not here yet.

Information in this knowledge base is not legal or licensing advice. Psychedelic law changes fast, so those records are re-checked every 30 days.

## Layout

```
library/kb/
  schema/kb.schema.json   the contract every record must meet (JSON Schema 2020-12)
  recheck.json            default re-check cycles, from the concept doc's upkeep table
  records/                the data: JSON arrays of records, one folder per place
    places.json
    us-nj/  sources.json  issuers.json  credentials.json  requirements.json  routes.json ...
  tools/validate_kb.py    checks everything below; standard library only
  tests/                  invented fixtures (place:zz-test) and the test runner
```

Any file name works inside `records/`; the validator reads every `.json` file. One folder per place and one file per record type keeps pull requests readable and lets a reviewer check a whole place at once.

## The 14 record types

| Type | What it is | Example id |
|---|---|---|
| place | A country, state, province, region or city, nested with `parent` | `place:us-nj` |
| source | A primary document a fact comes from, with its tier and retrieval date | `source:us-nj:njac-13-34c` |
| issuer | Board, committee, agency or regulator that grants a credential | `issuer:us-nj:adc-committee` |
| credential | License, certification, registration, authorisation, permit or degree | `credential:us-nj:lcadc` |
| requirement | One thing a person must do: degree, hours, exam, training, an existing license | `requirement:us-nj:lcadc-supervised-hours` |
| route | An ordered set of requirements that earns a credential (original, endorsement, reciprocity, grandfather, upgrade) | `route:us-co:clinical-facilitator-original` |
| fee | An amount, currency, stage and any waiver | `fee:us-nj:lcadc-exam` |
| exam | The exam, who runs it and which credentials accept it | `exam:us:nce` |
| rule | Statute, regulation, guidance or court decision, with status (in force, proposed, adopted pending, repealed) | `rule:us-or:oar-333-333` |
| standard | Ethics code, competency framework or curriculum standard | `standard:us:naadac-ethics` |
| organization | Professional association, certifying body, exam vendor, training program, employer | `organization:us:naadac` |
| labor | One labor-market figure for an occupation code and place | `labor:us-nj:sa-counselor-median` |
| opening | A sample job posting, kept only while it is open | `opening:us-nj:ymca-counselor` |
| question | Something the sources leave unclear, and who can answer it | `question:us-nj:shared-hours` |

Ids are `type:place:slug`, where the place part is the place id without `place:`. Places use ISO 3166 codes in lowercase (`us`, `us-nj`, `au`, `gb-eng`), with a local slug for cities and counties (`us-co-denver`). National records such as an exam used in every state sit under the country (`exam:us:nce`).

Every record except places and sources carries `name`, `place`, `sources` (each citation names a source record and a locator such as a section or page), and `checked`, the last date someone compared it with its sources. Records may also carry `psychedelic: true`, which moves them to the 30-day cycle, and `verified`, a log of the review passes (walkthrough, team review, independent agent, practitioner).

## Source rules

Every fact has to cite at least one `primary` or `official_copy` source. The validator refuses a record that cites only aggregators or mirrors.

| Tier | Means | Examples |
|---|---|---|
| primary | The issuer, legislature or official register itself | njconsumeraffairs.gov rule PDFs, oregon.gov OHA pages, Oregon Secretary of State OARD, TGA guidance |
| official_copy | A government-run copy | New Jersey State Library scans of N.J.A.C. |
| official_aggregator | A government compilation; use it to find sources, not to cite requirements | CareerOneStop License Finder (states report on their own schedule and not all report) |
| secondary | Anything else | Justia and Cornell LII copies of state codes |

## Where primary sources live

This is the map for building records place by place. Research done Dec 2, 2026; Step 2 confirms each one as the reference cases are built.

**United States, state level.** Each licensed role usually needs: the statute (legislature site), the administrative code chapter (the agency's own PDF or the state register), recent register notices for amendments and readoptions, the board or committee page, the fee schedule, the application forms, and the public license lookup. New Jersey's alcohol and drug counselor rules, N.J.A.C. 13:34C, come from a committee under the Board of Marriage and Family Therapy Examiners, which is why issuers can nest with `parent`. The current readoption took effect Dec 28, 2023 and expires Dec 28, 2030, so `expires` dates on rules matter.

**United States, federal.** BLS (Occupational Employment and Wage Statistics, Employment Projections) for labor figures, keyed by SOC code; O\*NET codes for occupation matching; CareerOneStop's License Finder and API for finding which agency issues what, updated about every four months.

**Psychedelic programs.**
- *Oregon.* ORS 475A and OAR 333-333, run by Oregon Health Authority's Oregon Psilocybin Services. Licenses run one year, and four hours of continuing education a year became a renewal condition on Jan 1, 2026. New rules implementing HB 4040 (Oregon Laws 2026, ch. 109) were proposed in 2026 and are expected to be adopted in early 2027. That is exactly the case `status: proposed` and the watch list are for.
- *Colorado.* Two regulators. Facilitator licenses (Facilitator, Clinical Facilitator, Facilitator in Training) come from DORA's Office of Natural Medicine Licensure under 4 CCR 755-1. Healing centers and other businesses come from the Department of Revenue's Natural Medicine Division under 1 CCR 213-1. DORA's FAQ describes an endorsement path for people holding an Oregon facilitator license for a year plus a Colorado secondary license, so `route.kind: endorsement` and `route.from` are needed from the start.
- *New Mexico.* The Medical Psilocybin Act (NMSA 26-2D, SB 219, 2025), run by the Department of Health, with implementation due by Dec 31, 2026. Its rules under 7.35 NMAC were still in draft and hearing stages in 2026, so records start as `proposed` or `unimplemented`.

**Outside the United States.**
- *European Union.* The EU Regulated Professions Database says which professions are regulated in each member state. ESCO gives occupation URIs and has a public API, the EU counterpart to O\*NET (stored in `codes.esco`).
- *Australia.* No license for psychedelic therapy as such. Specialist psychiatrists registered with Ahpra apply for TGA Authorised Prescriber approval, which needs Human Research Ethics Committee sign-off, to use MDMA (PTSD) or psilocybine (treatment-resistant depression). That is a `credential.kind: authorisation` built on top of an existing registration, which is the overlay pattern the concept doc describes.
- *United Kingdom, Canada and other places.* To be mapped in Step 3, starting from each country's statutory regulator registers.

## Re-check cycles

From the concept doc's upkeep table, encoded in `recheck.json`:

| Records | Every |
|---|---|
| Anything marked `psychedelic` | 30 days |
| Fees, exams, and application or exam requirements | 3 months |
| Credentials, requirements, routes, rules, issuers | 12 months, and whenever a rule change is announced |
| Organizations and standards | 6 months |
| Labor figures | on the agency's next release (`nextRelease`) |
| Sample openings | when they close, or after 30 days |

A rule with status `proposed` or `adopted_pending` puts every record it `governs` on the due list until the change lands.

## Running the checks

```
python3 library/kb/tools/validate_kb.py           # check the real records
python3 library/kb/tools/validate_kb.py --write-format   # tidy formatting before a commit
python3 library/kb/tests/run_tests.py             # prove the checker still catches what it should
```

Errors fail the run. Warnings (pending rule changes, closed postings) and due re-checks are listed so whoever does upkeep knows what to look at.

## Review before a case counts as done

From the concept doc's decisions: Joseph walks Justin and Luke through it on a screen share, they review the pull request for structure and readability, then an independent check re-verifies every cited fact against its source. The independent check can run as many times as needed through a verifier agent or skill. Each pass is logged in the record's `verified` list.
