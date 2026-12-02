# Find Your Pathway

IPN's asynchronous career pathways resource (Intercollegiate Psychedelics Network, OI-22). Draft for the IPN team; not yet approved by the Board for members.

## What's here

| Path | What it is |
|---|---|
| `index.html` | v0.3 preview (dark plum brand draft): IPN-branded redesign with a guided self-check, live pathway panel, career map, education routes, library, member benefits, and contribution forms |
| `archive/v0.1.html` | v0.1, the first version shared with the team on Oct 14, 2026 |
| `library/resources.json` | Snapshot of the resource library (134 entries as of Oct 25, 2026, matching the build demoed at the Oct 25 Community sync) |
| `library/kb/` | Step 1 of the Pathway Breakdown Engine: knowledge-base schema, re-check cycles, validator and tests. No reference-case data yet. See `library/kb/README.md` |

## How it runs today

The page is a single HTML file, also published as a Claude artifact. Inside Claude, the library, suggestions, feedback, usage counts, translations and saved plans live in the artifact's database (`window.claude.use("db")`). Anywhere else (a local server, Netlify), the page loads the library read-only from `library/resources.json`; suggestions, feedback, saved plans and translation need the Claude database and stay off. To preview locally, run `python3 -m http.server` in this folder and open http://localhost:8000 (opening the file directly blocks the fetch). Moving it onto the IPN website or member portal means swapping that data layer for the site's own backend.

## Design

The page follows the IPN-Media brand guide draft of 13 Oct 2026 (github.com/justincornetta/IPN-Media), which makes dark plum the default on every IPN surface. Plum page `#49305E` and panels `#604175` / `#754B9E`, deep purple `#2B1A40` for the hero and pathway bands, text `#F8F4FC` and `#E2D6EE`, and Sunflower `#FFD23F` reserved for one statement per section and for "you" on the pathway. Poppins 700 for headings, Work Sans for everything else. Program cards use the guide's master card with an Active or In Development badge. The guide is still a draft under Media, so expect these choices to change.

The four need-states (Curious Explorer, Pathway Seeker, Emerging Specialist, Professional in Psychedelics) come from the IPN Business Model 2026.

## Working together

Changes go through a pull request reviewed by one other person.
