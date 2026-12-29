"""Projects wanted: for every country, each kind of experience career routes need there, what already supplies
it, and where IPN live projects are still missing. Writes explorer/wanted.json (the board's Projects wanted
view, with a place picker) and library/kb/PROJECTS-WANTED.md (the recruiting list for people).

A row is marked "IPN project needed" when IPN live projects can supply that experience and no real
(non-example) IPN project open in that country gives it.
"""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from common import KB, EXPLORER
import engine

TODAY = '2026-12-17'
FIELD = {'clinical': 'Clinical', 'research': 'Research', 'pharmacology': 'Pharmacology', 'facilitation': 'Facilitation',
         'harm-reduction': 'Harm reduction', 'law-policy': 'Law and policy', 'education': 'Education', 'advocacy': 'Advocacy',
         'industry': 'Industry', 'media': 'Media'}


def in_country(x, cc):
    pl = x.get('place') or ''
    if pl == cc or pl.startswith(cc + '-'):
        return True
    return x.get('mode') == 'remote' and x.get('remoteIn') in (None, '', cc)


def rows_for(kb, place, roles, pts, feed):
    R = kb['records']
    cc = place.split(':', 1)[1]
    need = collections.defaultdict(lambda: {'roles': set(), 'fields': collections.Counter(), 'steps': 0, 'empty': 0, 'orgs': set()})
    for ro in roles:
        b = engine.breakdown(kb, ro['id'], place, today=TODAY)
        for s in b['steps']:
            if s['status'] == 'done':
                continue
            for pt in s['projectTypes']:
                n = need[pt]
                n['roles'].add(ro['name']); n['fields'][ro['field']] += 1; n['steps'] += 1
                n['empty'] += not s['opportunities']
                n['orgs'].update(R[o]['name'] for o in s['opportunities'])
    live = collections.defaultdict(collections.Counter)
    for x in feed:
        if in_country(x, cc):
            for pt in x.get('projectTypes') or []:
                live[pt][x['component'] + (':example' if x.get('example') else '')] += 1
    rows = []
    for pid, n in need.items():
        p, l = pts[pid], live.get(pid, {})
        rows.append({
            'id': pid, 'name': p['name'], 'does': p['does'], 'supplies': p['supplies'], 'hosts': p.get('hosts', ''),
            'careers': len(n['roles']), 'careerNames': sorted(n['roles']), 'fields': [FIELD.get(f, f) for f, _ in n['fields'].most_common()],
            'steps': n['steps'], 'stepsEmpty': n['empty'], 'orgCount': len(n['orgs']), 'orgs': sorted(n['orgs'])[:3],
            'listings': {'project': l.get('project', 0), 'projectExamples': l.get('project:example', 0),
                         'fellowship': l.get('fellowship', 0), 'posted': l.get('posted', 0) + l.get('posted:example', 0)},
            'priority': 'project' in p['supplies'] and l.get('project', 0) == 0,
        })
    rows.sort(key=lambda r: (not r['priority'], -r['stepsEmpty'], -r['careers'], r['name']))
    return rows


def main():
    kb = engine.load(); R = kb['records']
    feed = json.load(open(os.path.join(EXPLORER, 'listings.json')))['listings']
    roles = sorted((r for r in R.values() if r['type'] == 'role'), key=lambda r: r['name'])
    pts = {p['id']: p for p in R.values() if p['type'] == 'projecttype'}
    countries = sorted((p for p in R.values() if p['type'] == 'place' and p.get('level') == 'country'),
                       key=lambda p: (p['id'] != 'place:us', p['name']))
    out = {}
    for c in countries:
        rows = rows_for(kb, c['id'], roles, pts, feed)
        out[c['id']] = {'name': c['name'], 'rows': [{k: v for k, v in r.items() if k != 'careerNames'} for r in rows],
                        'stepsEmpty': sum(r['stepsEmpty'] for r in rows), 'steps': sum(r['steps'] for r in rows)}
        if c['id'] == 'place:us':
            us_rows = rows
    json.dump({'asOf': TODAY, 'places': out}, open(os.path.join(EXPLORER, 'wanted.json'), 'w'), separators=(',', ':'), ensure_ascii=False)

    SW = engine.SUPPLY_WORDS
    L = ['# Projects wanted: where IPN live projects are needed', '',
         f'Generated {TODAY} from the Find Your Pathway knowledge base by `tools/connect/wanted.py`; rebuilt with every run of '
         '`tools/build_connect.py`. Each row is a kind of hands-on experience that career routes require, worked backwards from the careers. '
         '"Who supplies it" maps to the five parts of IPN Connect: three automated (career routes, organizations, the recently posted jobs feed) '
         'and two filled by IPN people (live projects from U-PEP faculty, investigators and IPN teams; the Fellowship). '
         'The IPN projects on the board today are examples, so every row that IPN projects can supply is still open. '
         'The board\'s Projects wanted view shows the same table for any country.', '',
         '## United States', '',
         '| Kind of experience | Careers that need it | Steps with nowhere to do it | Organizations on those steps | Who supplies it | Hosts to approach |',
         '|---|---|---|---|---|---|']
    for r in us_rows:
        name = f"**{r['name']}**" if r['priority'] else r['name']
        L.append(f"| {name} | {r['careers']} | {r['stepsEmpty']} of {r['steps']} | {r['orgCount']}"
                 f"{(': ' + ', '.join(r['orgs'])) if r['orgs'] else ''} | {', '.join(SW[x] for x in r['supplies'])} | {r['hosts']} |")
    L += ['', 'Bold rows are the ones IPN live projects should fill and have no real listing yet.', '',
          '## Every country', '', 'Route steps (all careers) whose experience has nowhere to be done there, and the kinds of experience most missing.', '',
          '| Country | Steps with nowhere to do it | Most missing |', '|---|---|---|']
    for pid, v in sorted(out.items(), key=lambda kv: -kv[1]['stepsEmpty']):
        top = [r for r in sorted(v['rows'], key=lambda r: -r['stepsEmpty']) if r['stepsEmpty']][:3]
        missing = '; '.join('{} ({})'.format(r['name'], r['stepsEmpty']) for r in top) or 'none'
        L.append(f"| {v['name']} | {v['stepsEmpty']} of {v['steps']} | {missing} |")
    L += ['', '## Careers behind each United States row', '']
    for r in us_rows:
        L += [f"**{r['name']}** ({r['careers']}): {', '.join(r['careerNames'])}", '']
    open(os.path.join(KB, 'PROJECTS-WANTED.md'), 'w').write('\n'.join(L))
    print(len(out), 'countries;', sum(r['priority'] for r in us_rows), 'US rows need an IPN project;',
          sum(v['stepsEmpty'] for v in out.values()), 'steps with nowhere to do it')


if __name__ == '__main__':
    main()
