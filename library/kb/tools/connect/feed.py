"""Build the explorer's listings feed (explorer/listings.json) from explorer/data/listings-source.json.

A listing belongs to one part of IPN Connect:
  project     IPN live projects (src 'ipn'): U-PEP faculty, investigators, IPN teams; a person approves each
  fellowship  the IPN Labs Fellowship (src 'fellowship')
  posted      recently posted jobs (src 'wip' or another feed)
Each listing names the project types it gives, so it lands on the route steps that need that experience.
When a listing doesn't name them, they're inferred from its type (IPN projects) or its roles' fields (jobs).
Unknown roles or places are reported, not dropped, so the checker on the page can hold the listing.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import EXPLORER, records

SOURCE = os.path.join(EXPLORER, 'data', 'listings-source.json')
OUT = os.path.join(EXPLORER, 'listings.json')

TYPE_PT = {'research': ['research-team-project'], 'clinical': ['clinical-practicum-site'], 'support': ['peer-support-volunteer'],
           'policy': ['policy-research-brief'], 'communications': ['published-work'], 'events': ['organizing-campaign'],
           'teaching': ['teaching-project'], 'translation': ['translation-project'], 'fellowship': ['research-fellowship-placement'],
           'operations': []}
FIELD_PT = {'research': ['research-team-project'], 'pharmacology': ['regulatory-quality-project'],
            'law-policy': ['policy-research-brief'], 'advocacy': ['organizing-campaign'], 'media': ['published-work']}
COMPONENT = {'ipn': 'project', 'fellowship': 'fellowship'}
DEFAULTS = {'city': '', 'place': None, 'pay': '', 'pref': [], 'req': [], 'stage': [], 'lang': '', 'elig': '', 'training': '',
            'timeText': '', 'roles': [], 'example': False}


def build(source=SOURCE, out=OUT, quiet=False):
    R = records()
    field = {r['id']: r.get('field') for r in R.values() if r['type'] == 'role'}
    places = {r['id'].split(':', 1)[1] for r in R.values() if r['type'] == 'place'}
    pts = {r['id'] for r in R.values() if r['type'] == 'projecttype'}
    src = json.load(open(source))
    problems = []
    listings = []
    for x in src['listings']:
        x = dict(DEFAULTS, **x)
        x.setdefault('component', COMPONENT.get(x.get('src'), 'posted'))
        if not x.get('projectTypes'):
            if x['component'] == 'posted':
                t = ['research-fellowship-placement'] if 'fellow' in x['title'].lower() else []
                for ro in x['roles']:
                    t += [p for p in FIELD_PT.get(field.get(ro), []) if p not in t]
            else:
                t = TYPE_PT.get(x.get('type'), [])
            x['projectTypes'] = ['projecttype:world:' + p for p in t]
        for ro in x['roles']:
            if ro not in field:
                problems.append(f"{x['id']}: unknown role {ro}")
        if x['place'] and x['place'] not in places:
            problems.append(f"{x['id']}: unknown place {x['place']}")
        for p in x['projectTypes']:
            if p not in pts:
                problems.append(f"{x['id']}: unknown project type {p}")
        listings.append(x)
    as_of = max([x.get('posted') or '' for x in listings] + [src.get('asOf', '')])
    feed = {'asOf': as_of,
            'about': 'Live listings feed for Find Your Pathway, supplied by IPN Labs Open Projects. In this prototype every IPN '
                     'project is an example, not a real posting. The posted jobs were read from Work in Psychedelics on 2026-12-07 '
                     'as examples; that feed is on hold while a direct partnership is discussed.',
            'listings': listings}
    with open(out, 'w') as f:
        json.dump(feed, f, indent=1, ensure_ascii=False)
    if not quiet:
        print(len(listings), 'listings', '|', len(problems), 'problems')
        for p in problems:
            print('  ', p)
    return feed, problems


if __name__ == '__main__':
    build()
