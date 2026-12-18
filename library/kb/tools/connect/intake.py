"""Add a listing to IPN Connect's feed: an IPN live project, a Fellowship cohort, or a posted job.

    python3 library/kb/tools/connect/intake.py listing.json            check, add, rebuild the feed
    python3 library/kb/tools/connect/intake.py listing.json --dry-run  check only, change nothing
    python3 library/kb/tools/connect/intake.py --template project      print a blank listing to fill in
    python3 library/kb/tools/connect/intake.py --close p17             close a listing (kept for the record)

The listing is checked against the listing standard that the board's checker applies (Shyam's Open Projects
standard), plus Find Your Pathway's tags: roles, place, and the kinds of experience it gives. A listing that
breaks the standard is still added, with status "review", so a coordinator sees why; nothing goes live
without a person approving it (set "review": "approved"). The pasted-text route: a person or Claude
(see the ipn-connect-listing-intake skill) turns a posting into this JSON first, then runs this script.
"""
import argparse, datetime as dt, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import EXPLORER, TOOLS, records

SOURCE = os.path.join(EXPLORER, 'data', 'listings-source.json')
TYPES = ['research', 'clinical', 'support', 'policy', 'communications', 'events', 'operations', 'teaching', 'translation', 'fellowship', 'job']
STAGES = ['Pathway Seeker', 'Emerging Specialist', 'Specialist', 'Leader']
UNPAID_HOURS_CAP = 10

TEMPLATES = {
    'project': {
        'src': 'ipn', 'title': '', 'host': '', 'trust': 'Why IPN trusts this host', 'desc': 'What the member will do',
        'type': 'research', 'mode': 'remote', 'place': None, 'city': '', 'remoteIn': None, 'hours': 5, 'weeks': 8,
        'pay': '', 'credit': 'What the member gets back (credit, letter, authorship)', 'supervisor': 'Who supervises',
        'roles': ['role:world:psychedelic-researcher'], 'projectTypes': ['projecttype:world:research-team-project'],
        'stage': ['Pathway Seeker'], 'req': [], 'pref': [], 'lang': 'English', 'training': '', 'elig': '',
        'ethics': 'na', 'posted': '', 'closes': '', 'example': False, 'review': 'pending'},
    'fellowship': {
        'src': 'fellowship', 'title': 'IPN Labs Fellowship: <cohort>', 'host': 'IPN Labs', 'trust': 'IPN program',
        'desc': '', 'type': 'fellowship', 'mode': 'remote', 'place': None, 'hours': 5, 'weeks': 12, 'pay': '',
        'credit': '', 'supervisor': 'IPN Labs Fellowship lead', 'roles': [], 'projectTypes': [], 'stage': [], 'req': [],
        'pref': [], 'lang': 'English', 'ethics': 'na', 'posted': '', 'closes': '', 'example': False, 'review': 'pending'},
    'job': {
        'src': 'posted', 'title': '', 'host': '', 'city': '', 'place': None, 'mode': 'in-person', 'remoteIn': None,
        'category': '', 'pay': 'paid', 'type': 'job', 'roles': [], 'apply': '', 'posted': '', 'example': False},
}


def standard(x):
    """Listing standard: (holds, notes). Holds keep a listing from going live until fixed; notes are worth a look."""
    holds, notes = [], []
    if x.get('type') == 'job':
        if not x.get('apply'):
            holds.append('No link to apply')
        return holds, notes
    if not x.get('title') or not x.get('host'):
        holds.append('Needs a title and a host')
    if not x.get('desc'):
        holds.append('No deliverable: say what the member will make or do')
    if not x.get('weeks'):
        holds.append('No fixed length')
    if not x.get('roles'):
        holds.append('No career tag: name at least one Find Your Pathway role')
    if not x.get('projectTypes'):
        holds.append('Name the kind of experience it gives, so it lands on the route steps that need it')
    if not x.get('supervisor'):
        holds.append('No supervisor named')
    if not x.get('pay') and not x.get('credit'):
        holds.append('Unpaid with nothing given back: add credit, a letter or authorship')
    if not x.get('pay') and (x.get('hours') or 0) > UNPAID_HOURS_CAP:
        holds.append(f'More than {UNPAID_HOURS_CAP} unpaid hours a week')
    if x.get('ethics') == 'pending':
        holds.append('Ethics approval pending')
    if x.get('mode') in ('in-person', 'hybrid') and not x.get('place'):
        holds.append('In person but no place')
    if not x.get('lang'):
        holds.append('Language not named')
    if x.get('type') == 'clinical' and not x.get('supervisor'):
        holds.append('Clinical contact needs a licensed supervisor')
    if not x.get('pay') and len(x.get('req') or []) >= 4:
        notes.append('Long requirement list for unpaid work: could shut out newer members')
    if not x.get('closes'):
        notes.append('No closing date: it will pause after 60 days')
    return holds, notes


def tags(x, R):
    problems = []
    roles = {r['id'] for r in R.values() if r['type'] == 'role'}
    places = {r['id'].split(':', 1)[1] for r in R.values() if r['type'] == 'place'}
    pts = {r['id'] for r in R.values() if r['type'] == 'projecttype'}
    problems += [f'Unknown role {r}' for r in x.get('roles') or [] if r not in roles]
    problems += [f'Unknown project type {p}' for p in x.get('projectTypes') or [] if p not in pts]
    if x.get('place') and x['place'] not in places:
        problems.append(f"Unknown place {x['place']} (use a place id such as us-nj, gb, ca-on)")
    if x.get('type') and x['type'] not in TYPES:
        problems.append(f"Unknown type {x['type']} (one of {', '.join(TYPES)})")
    problems += [f'Unknown career stage {s}' for s in x.get('stage') or [] if s not in STAGES]
    for d in ('posted', 'closes'):
        if x.get(d) and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', x[d]):
            problems.append(f'{d} must be a date like 2027-01-31')
    return problems


def next_id(src, existing):
    prefix = {'ipn': 'p', 'fellowship': 'f'}.get(src, 'j')
    n = max([int(i[1:]) for i in existing if i[:1] == prefix and i[1:].isdigit()] + [0]) + 1
    return f'{prefix}{n}'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('listing', nargs='?', help='a JSON file with one listing, or - to read it from standard input')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--template', choices=sorted(TEMPLATES))
    ap.add_argument('--close', metavar='ID')
    a = ap.parse_args()

    if a.template:
        print(json.dumps(TEMPLATES[a.template], indent=1, ensure_ascii=False))
        return
    src = json.load(open(SOURCE))
    if a.close:
        hit = [x for x in src['listings'] if x['id'] == a.close]
        if not hit:
            sys.exit(f'No listing {a.close}')
        hit[0]['closes'] = dt.date.today().isoformat()
        hit[0]['closedBy'] = 'intake'
    else:
        if not a.listing:
            ap.error('give a listing file, --template or --close')
        x = json.load(sys.stdin if a.listing == '-' else open(a.listing))
        R = records()
        x.setdefault('posted', dt.date.today().isoformat())
        if not x.get('posted'):
            x['posted'] = dt.date.today().isoformat()
        problems = tags(x, R)
        holds, notes = standard(x)
        print('Tags:', 'ok' if not problems else '')
        for p in problems:
            print('  fix:', p)
        print('Listing standard:', 'meets it' if not holds else '')
        for h in holds:
            print('  held:', h)
        for n in notes:
            print('  worth a look:', n)
        if problems:
            sys.exit('Not added: fix the tags above first.')
        if a.dry_run:
            print('Dry run: nothing changed.')
            return
        x['id'] = x.get('id') or next_id(x.get('src', 'ipn'), [y['id'] for y in src['listings']])
        if any(y['id'] == x['id'] for y in src['listings']):
            sys.exit(f"A listing {x['id']} already exists")
        if holds and x.get('src') != 'posted':
            x['review'] = 'review'
        src['listings'].append(x)
        print(f"Added {x['id']}: {x.get('title')} (review: {x.get('review', 'n/a')})")
    with open(SOURCE, 'w') as f:
        json.dump(src, f, indent=1, ensure_ascii=False)
    subprocess.run([sys.executable, os.path.join(TOOLS, 'connect', 'feed.py')], check=True)
    print('Feed rebuilt. Run library/kb/tools/build_connect.py to refresh Projects wanted and the page.')


if __name__ == '__main__':
    main()
