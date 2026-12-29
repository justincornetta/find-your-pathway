"""Build the explorer page from the knowledge base.

Writes, in explorer/:
  engine.json  the records the route engine reads (the same engine as library/kb/tools/engine.js)
  kb.json      refreshes its organization list and counts from the records (the rest of kb.json, the
               place-by-place explorer data, is kept as built)
  index.html   one page: Explore careers, Build my route, Open projects, the pull request and gaps views
Sources live in explorer/src/: index-base.html, route-view.html, board-view.html, listings.js.
"""
import collections, json, os, shutil, sys

SRC = os.path.dirname(os.path.abspath(__file__))
EXPLORER = os.path.dirname(SRC)
KB = os.path.join(os.path.dirname(EXPLORER), 'library', 'kb')
sys.path.insert(0, os.path.join(KB, 'tools'))
import engine

KEEP = {
    'place': ['name', 'parent', 'members', 'level'],
    'role': ['name', 'field', 'alsoIn', 'related', 'licensed', 'credentials', 'summary', 'licenseVia', 'outlook', 'interests'],
    'funding': ['name', 'kind', 'provider', 'url', 'covers', 'eligibility', 'amount', 'roles', 'fields', 'levels', 'stepKinds', 'held'],
    'program': ['name', 'kind', 'status', 'url', 'does', 'roles', 'fields', 'stepKinds', 'projectTypes'],
    'practice': ['name', 'topic', 'summary', 'roles', 'fields', 'licensed'],
    'signal': ['name', 'summary', 'date', 'fields', 'roles'],
    'route': ['name', 'kind', 'role', 'credential', 'from', 'steps', 'fees', 'summary'],
    'requirement': ['name', 'kind', 'summary', 'quantity', 'refs', 'anyOf', 'conditions', 'typicalTime', 'tuitionLevel', 'timing'],
    'tuition': ['name', 'level', 'low', 'high', 'currency', 'per', 'year', 'basis'],
    'fee': ['name', 'for', 'stage', 'amount', 'currency', 'per', 'audience', 'waivedIf'],
    'question': ['name', 'about', 'askOf', 'status'],
    'rule': ['name', 'summary', 'status', 'governs', 'effective'],
    'organization': ['name', 'kind', 'url', 'role', 'relatedTo', 'offers', 'careers', 'serves'],
    'projecttype': ['name', 'field', 'satisfies', 'does', 'deliverable', 'hoursPerWeek', 'months', 'supervisor', 'supplies', 'hosts', 'notes'],
    'issuer': ['name'],
    'credential': ['name'],
}
COMMON = ['id', 'type', 'place', 'sources', 'checked', 'psychedelic', 'recheckDays']


def engine_json(kb):
    R = kb['records']
    out, used = {}, set()
    for r in R.values():
        t = r['type']
        if t not in KEEP or (t == 'question' and r.get('status') != 'open'):
            continue
        if t == 'organization' and not (r.get('psychedelic') or r.get('offers')):
            continue
        d = {k: r[k] for k in COMMON + KEEP[t] if k in r}
        if t in ('issuer', 'credential'):
            d = {k: r[k] for k in ('id', 'type', 'name')}
        out[r['id']] = d
        used.update(c['source'] for c in r.get('sources') or [])
        used.update(c['source'] for c in ((r.get('outlook') or {}).get('growth') or {}).get('sources') or [])
        for e in r.get('typicalTime') or []:
            used.update(c['source'] for c in e['sources'])
    used.add(engine.WORK_YEAR_SOURCE)
    for i in sorted(used):
        s = R.get(i)
        if s:
            out[i] = {'id': i, 'type': 'source', 'name': s.get('name'), 'url': s.get('url'), 'tier': s.get('tier')}
    bundle = {'records': out, 'recheck': {'days': kb['recheck'].get('days', {})}, 'oppsChecked': kb['oppsChecked'],
              'dataAsOf': max((r.get('checked') or '') for r in R.values())}
    json.dump(bundle, open(os.path.join(EXPLORER, 'engine.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    return len(out)


def kb_json(kb):
    R = kb['records']
    path = os.path.join(EXPLORER, 'kb.json')
    D = json.load(open(path))
    orgs = []
    for o in sorted((r for r in R.values() if r['type'] == 'organization'), key=lambda o: o['id']):
        if not (o.get('psychedelic') or o.get('offers')):
            continue
        orgs.append({'sv': [x.split(':')[1] for x in o.get('serves') or []], 'pl': o['place'].split(':')[1], 'n': o['name'],
                     'k': o.get('kind'), 'u': o.get('url'), 'ro': o.get('role'), 'no': o.get('notes'), 'rel': o.get('relatedTo') or [],
                     'of': o.get('offers') or []})
    D['orgs'] = orgs
    D['counts'] = dict(collections.Counter(r['type'] for r in R.values()))
    D['tiers'] = dict(collections.Counter(r.get('tier') for r in R.values() if r['type'] == 'source'))
    D['pts'] = {p['id']: {'n': p['name'], 'd': p['does'], 'su': p['supplies']} for p in R.values() if p['type'] == 'projecttype'}
    D['ptBy'] = {}
    for p in R.values():
        if p['type'] == 'projecttype':
            for q in p['satisfies']:
                D['ptBy'].setdefault(q, []).append(p['id'])
    json.dump(D, open(path, 'w'), separators=(',', ':'))
    return len(orgs)


def assemble():
    rd = lambda n: open(os.path.join(SRC, n)).read()
    v, bv, s, lst = rd('route-view.html'), rd('board-view.html'), rd('index-base.html'), rd('listings.js')
    eng = open(os.path.join(KB, 'tools', 'engine.js')).read()
    s = s.replace('<nav class="wrap tabs" aria-label="Views"><a href="#explore">Explore careers</a>',
                  '<nav class="wrap tabs" aria-label="Views"><a href="#route">Build my route</a><a href="#explore">Explore careers</a><a href="#board">Open projects</a>')
    s = s.replace("const ok=['explore','pull-request','gaps'].includes(v)?v:'explore'",
                  "const ok=['route','explore','board','pull-request','gaps'].includes(v)?v:'explore'")
    i = s.index('</main>')
    s = s[:i] + v[:v.index('<script>')] + bv[:bv.index('<script>')] + s[i:]
    j = s.rindex('</body>')
    s = s[:j] + '<script>\n' + eng + '\n</script>\n<script>\n' + lst + '\n</script>\n' + bv[bv.index('<script>'):] + '\n' + v[v.index('<script>'):] + '\n' + s[j:]
    open(os.path.join(EXPLORER, 'index.html'), 'w').write(s)
    return len(s)


def main():
    kb = engine.load()
    n = engine_json(kb)
    o = kb_json(kb)
    size = assemble()
    print(f'engine.json {n} records | kb.json {o} organizations | index.html {size // 1024} KB')


if __name__ == '__main__':
    main()
