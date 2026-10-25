# Find Your Pathway

IPN's asynchronous career pathways resource (Intercollegiate Psychedelics Network, OI-22). Draft for the IPN team; not yet approved by the Board for members.

## What's here

| Path | What it is |
|---|---|
| `index.html` | v0.2 preview: IPN-branded redesign with a guided self-check, live pathway panel, career map, education routes, library, member benefits, and contribution forms |
| `archive/v0.1.html` | v0.1, the first version shared with the team on Oct 14, 2026 |
| `library/resources.json` | Snapshot of the resource library (114 entries; 19 added from the Horizons 2026 Community Allies list on Oct 23, 2026) |

## How it runs today

The page is a single HTML file published as a Claude artifact. The library, suggestions, feedback, usage counts, translations and saved plans live in the artifact's database (`window.claude.use("db")`), so opening `index.html` directly in a browser shows the layout with an empty library. Moving it onto the IPN website or member portal means swapping that data layer for the site's own backend.

## Design

Colors, type and logo follow the IPN website (Poppins, Work Sans, violet `#7040A0`, ink `#2B1A40`, sun `#FFD23F`). The four need-states (Curious Explorer, Pathway Seeker, Emerging Specialist, Professional in Psychedelics) come from the IPN Business Model 2026.

## Working together

Changes go through a pull request reviewed by one other person.
