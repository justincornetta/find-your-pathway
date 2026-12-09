# Knowledge base for the Pathway Breakdown Engine

Step 1 of the buildout plan in the concept doc *Find Your Pathway: Pathway Breakdown Engine (Concept & Buildout Plan)*. This folder is the skeleton only: the structure every fact will be filed in, and the checks that keep it clean. Regions get filled in one at a time after this, starting with the two reference cases (New Jersey, then Oregon or Colorado).

Information in this knowledge base is not legal or licensing advice. Psychedelic law changes fast, so those records are re-checked every 30 days.

## Layout: largest place to smallest

```
library/kb/
  schema/kb.schema.json   the contract every record must meet (JSON Schema 2020-12)
  recheck.json            default re-check cycles, from the concept doc's upkeep table
  records/
    us/                   United States, federal level
      place.json  rules.json  issuers.json  ...
      nj/                 New Jersey, inside the US
        place.json  rules.json  credentials.json  ...
      or/                 Oregon
      co/                 Colorado
  tools/validate_kb.py    checks everything; standard library only
  tests/                  invented fixtures (place:zz) and the test runner
```

Each folder holds what is true at that level, and the folders nest the way the law does. Federal rules sit in `records/us/`; New Jersey's own rules sit in `records/us/nj/`; a city would sit one level further down. A breakdown for someone in New Jersey reads down the chain, federal first, then state, so each level only holds what it adds. Other countries follow the same pattern (`records/au/`, `records/gb/eng/`), and the checker refuses a record filed in the wrong folder.

## The 14 record types

| Type | What it is | Example id |
|---|---|---|
| place | A country, state, province, region or city; one per folder | `place:us-nj` |
| source | A primary document a fact comes from, with its tier and retrieval date | `source:us-or:oar-333-333` |
| issuer | Board, committee, agency or regulator that grants a credential | `issuer:us-or:ops` |
| credential | License, certification, registration, authorisation, permit or degree | `credential:us-or:psilocybin-facilitator` |
| requirement | One thing a person must do: degree, hours, exam, training, an existing license | `requirement:us-or:approved-training` |
| route | An ordered set of requirements that earns a credential (original, endorsement, reciprocity, grandfather, upgrade) | `route:us-co:facilitator-endorsement` |
| fee | An amount, currency, stage and any waiver | `fee:us-or:facilitator-license` |
| exam | The exam, who runs it and which credentials accept it | `exam:us:nce` |
| rule | Statute, regulation, guidance, scheduling decision or court decision, with status (in force, proposed, adopted pending, repealed) | `rule:us:csa-schedule-i` |
| standard | Ethics code, competency framework or curriculum standard | `standard:us:naadac-ethics` |
| organization | Professional association, certifying body, exam vendor, training program | `organization:us:naadac` |
| question | Something the sources leave unclear, and who can answer it | `question:us-co:training-reciprocity` |
| role | A destination a member is working toward, licensed or not (researcher, coordinator, attorney, facilitator), tagged by field | `role:world:clinical-research-coordinator` |
| term | Glossary entry: an acronym, what it stands for, a plain definition, the official link and the records it belongs to | `term:us:dea` |

Ids are `type:place:slug`. Places use ISO 3166 codes in lowercase, and the place part of an id matches the folder path joined with hyphens (`records/us/nj/` holds `...:us-nj:...`).

Every record except places and sources carries `name`, `place`, `sources` (each citation names a source record and a locator such as a section or page), and `checked`, the last date someone compared it with its sources. Records may also carry `substances`, an open list of lowercase names (psilocybin, mdma, ketamine, cannabis and any other a region needs). Each substance tends to bring its own credentials and roles, and what is allowed varies by substance and by place; `psychedelic: true`, which moves them to the 30-day cycle; and `verified`, a log of the review passes (walkthrough, team review, independent agent, practitioner).

## Roles, fields and support links

Not every road ends in a license. A **role** is the destination (psychedelic clinical researcher, clinical research coordinator, drug-policy attorney), and a **route** can end at a role, a credential, or both, mixing degrees, positions, fellowships, experience and credentials as steps. Roles sit in `records/world/` with the steps that are the same everywhere; place layers add what differs (a state license, a national registration). Fields are built one at a time: research first. A role's `alsoIn` lists the other fields it overlaps; `distinctions` names similar roles a member might confuse with it and says, in a sentence or two, where the paths split (training, credential, scope or setting), so overlap is explained rather than hidden.

Any record can carry `supports`: where to send a member for help with that step, as a library id from `library/resources.json`, a record such as an organization, or an outside link, each with a line on why it helps. The checker refuses a library id that isn't in the library.

## Acronyms and links

Members should never meet unexplained letters. The checker fails on any acronym in text a member reads (names, summaries, scopes, notes, conditions, distinctions) unless it is spelled out in a name as `Full Name (ACR)`, is a credential's `abbrev`, or has a **term** record in that place's `glossary.json`. Each term gives what it stands for, a plain definition, the official site and the records it belongs to. Every credential carries a `url` to its own page on the issuer's site (the issuer's homepage where no deeper official page was found), alongside the issuer record's own `url`. When a place is added, its agencies, laws and exams go into its glossary as the place is built.

## How a US state is built

Every state follows the same checklist, so states can be built in batches and reviewed together.

1. **Baseline legal status** (`rule:<state>:baseline-legal-status`): where the state's own law lists psilocybin, MDMA and the other psychedelics, what possession is classed as, any decriminalization or trigger law, and the legal paths that exist anyway (FDA trials, prescribed ketamine, the federal peyote exemption), linked to the federal rules through `related`. Every state gets one, including states with no psychedelic law: no law means illegal under both state and federal law, and members in those states need that stated plainly.
2. **Psychedelic law** for the state: programs, decriminalization, task forces and pending bills, as rules with a status. States with a program also get their facilitator and business licenses.
3. **Licensing boards** for the core licenses members ask about: professional counselor, clinical social worker, marriage and family therapist, psychologist, addiction counselor levels, peer specialist, registered nurse, nurse practitioner prescriptive authority, physician, physician assistant and pharmacist. Each license gets its issuer, a direct link, a route (degree, candidate registration, supervised hours, exams) and fees. National exams and degrees are reused from `records/us/` and `records/world/`, so a state adds only what differs.
4. **Harm reduction law**: syringe services, paraphernalia exemptions and drug-checking equipment.
5. **Glossary** entries for the state's agencies, candidate titles and laws.
6. **Questions** only for genuine gaps the sources leave, such as a fee no primary source lists. A question never stands in for a core license: research the board's rules, forms and fee schedule first.

Source rules:
- Requirements come from the board's own pages, the statute or the regulation, using a mirror such as Cornell LII or public.law (flagged as secondary) when the official copy cannot be read.
- Fees come only from a primary source (fee rule, fee schedule or the board's form), or from a dated secondary source flagged in `notes`. If neither exists, or secondary sources disagree, no fee is recorded and the license gets an open question instead of a guess.
- Every license gets its own fee search, separate from the requirements search: the board's fee table, the renewal box on the program page, the application form PDF and the fee rule in the administrative code. The build stops on a license with no fees unless its `fee_note` says where those searches looked. Fees found on a later pass go in `fees.py` in the build scripts. A broken fee-schedule link is not the end of the search: the application form usually prints the same fees. `tools/fee_gaps.py` writes `FEE-GAPS.md`, the running list of credentials whose fees are still unpublished, for a final pass once every place is built.
- Each state is checked as it is built: the validator and the tests.
- When a state is finished, add it to `complete` in `tools/coverage.json`. The validator then fails if the state lacks any core license or the baseline rule. A state that genuinely has no license for a role (Alabama has no state addiction counselor license) gets an exception in that file pointing to the record that explains it.

States are built with `build_state.py`; each state's data lives in its own module.

## Sources

Every source record is tagged with a tier: `primary` (the issuer, legislature or official register), `official_copy` (a government-run copy), `official_aggregator` (a government compilation such as CareerOneStop) or `secondary` (anything else, such as Justia or Cornell copies). The tier is recorded now; whether a fact may rest on aggregator or secondary sources alone is on hold and not enforced yet.

## Where primary sources live

The map for filling regions in. Research done Dec 2, 2026; each entry is confirmed when its region is built.

**United States, federal.** The Controlled Substances Act and DEA scheduling, which every state layer sits under (each compound's current schedule is confirmed when the US layer is built); FDA for research and approvals; O\*NET and BLS occupation descriptions for what each role involves (pay and job-market figures are deliberately left out: breakdowns show the road, not job listings or wages); CareerOneStop's License Finder for finding which state agency issues what.

**United States, state level.** For each licensed role: the statute (legislature site), the administrative code chapter (the agency's own PDF or the state register), register notices for amendments and readoptions, the board or committee page, the fee schedule, the forms, and the public license lookup. Issuers can nest (a committee under a board), and rules carry expiry dates where the state readopts on a cycle.

**Psychedelic programs.**
- *Oregon.* ORS 475A and OAR 333-333, run by Oregon Health Authority's Oregon Psilocybin Services. Licenses run one year, and four hours of continuing education a year became a renewal condition on Jan 1, 2026. New rules implementing HB 4040 (Oregon Laws 2026, ch. 109) were proposed in 2026 and are expected to be adopted in early 2027, the case `status: proposed` and the watch list exist for.
- *Colorado.* Two regulators. Facilitator licenses (Facilitator, Clinical Facilitator, Facilitator in Training) come from DORA's Office of Natural Medicine Licensure under 4 CCR 755-1; healing centers and other businesses come from the Department of Revenue's Natural Medicine Division under 1 CCR 213-1. DORA describes an endorsement path for people holding an Oregon facilitator license for a year plus a Colorado secondary license, so routes other than the standard one are supported from the start.
- *New Mexico.* The Medical Psilocybin Act (NMSA 26-2D), run by the Department of Health, due to launch by Dec 31, 2026, with its rules under 7.35 NMAC still in draft in 2026. A later region.

**Outside the United States.**
- *European Union.* The EU Regulated Professions Database says which professions are regulated in each member state; ESCO gives occupation URIs and a public API (stored in `codes.esco`).
- *Australia.* Specialist psychiatrists registered with Ahpra apply for TGA Authorised Prescriber approval, with ethics committee sign-off, to use MDMA (PTSD) or psilocybine (treatment-resistant depression): a `credential.kind: authorisation` on top of an existing registration.
- *United Kingdom, Canada and other places.* Mapped when those regions are built.

## Re-check cycles

From the concept doc's upkeep table, encoded in `recheck.json`:

| Records | Every |
|---|---|
| Anything marked `psychedelic` | 30 days |
| Fees, exams, and application requirements | 3 months |
| Credentials, other requirements, routes, rules, issuers | 12 months, and whenever a rule change is announced |
| Organizations and standards | 6 months |
| Each researched place, searched again for new opportunities (`asOf` in `tools/opportunities-checked.json`) | 3 months |

A rule with status `proposed` or `adopted_pending` puts every record it `governs` on the due list until the change lands.

Counts that keep growing, such as a trial's number of sites, aren't written into records; the record links the registry instead.

The checker only flags what is due when someone runs it. Whether and how it runs on a schedule is for Justin and Luke to decide.

## Running the checks

```
python3 library/kb/tools/validate_kb.py                  # check the real records
python3 library/kb/tools/validate_kb.py --write-format   # tidy formatting before a commit
python3 library/kb/tests/run_tests.py                    # prove the checker still catches what it should
```

Errors fail the run. Warnings (pending rule changes) and due re-checks are listed so whoever does upkeep knows what to look at.

## Review before a region counts as done

From the concept doc's decisions: Joseph walks Justin and Luke through it on a screen share, they review the pull request for structure and readability, then an independent check re-verifies every cited fact against its source, as many times as needed through a verifier agent or skill. Each pass is logged in the record's `verified` list.

## The engine

`tools/engine.py` turns a student's answers (role, place, degrees, credentials held) into a route, following the signed-off rules in the Claude Doc *Find Your Pathway: how the engine builds a route*. It adds no facts: every line names its record, and every record names its sources.

```
python3 library/kb/tools/engine.py --role psilocybin-facilitator --place us-or --degree high_school
python3 library/kb/tools/engine.py --role mental-health-counselor --place us-co --degree bachelors:psychology --format json
```

`tools/opportunities-checked.json` lists the places whose opportunities have been researched, so the engine can tell "none found" from "not researched yet". `tests/test_engine.py` checks each rule on invented places and runs with the other tests. `samples/` holds the six sample breakdowns for sign-off.

`tools/engine.js` is the same engine in JavaScript, used by the explorer's "Build my route" page. It must give the same output as `engine.py`; on December 8, 2026 the two matched on all 1,848 role and place combinations checked.

Typical lengths: requirements can carry `typicalTime` (a sourced low and high, by place), and hours with no weekly limit are converted at full-time to half-time on a 2,087-hour work year. Totals read "about X years" or "about X–Y years" and list any step whose length is not recorded.
