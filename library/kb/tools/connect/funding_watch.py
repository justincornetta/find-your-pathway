#!/usr/bin/env python3
"""Funding watch: recheck every funding record against its own page and keep a review queue.

Funding changes faster than licensing: amounts are set each year, programs pause, deadlines move. This tool
reads each funding record's page, compares what it finds with the record and with the last approved snapshot,
and puts anything that changed in a review queue for a person (the funding coordinator) to approve or hold.
New funding found by research goes in the same queue as a held draft and is shown to members only once approved.

  funding_watch.py check [--offline DIR | --pages DIR] [--only ID]   read the pages, update the queue
  funding_watch.py queue                               list open items
  funding_watch.py approve ITEM [--note TEXT]          accept what the page says now; the record counts as checked today
  funding_watch.py hold ITEM [--note TEXT]             hide the record from members until it is fixed
  funding_watch.py draft FILE                          add a new funding record as a held draft for review

Files: library/kb/review/funding-queue.json (the queue), funding-snapshots.json (what was last approved) and
FUNDING-REVIEW.md (the queue for people). --offline reads saved pages (DIR/<record id with : as _>.html) instead
of the web, for tests and for machines without network access; --pages uses saved pages (.html, or .txt as copied from a
browser) where there are any and the web for the rest, for sites that block automated reading or build pages with scripts. --today sets the date (default: today).
Changing a record (approve, hold, draft) needs a rebuild: python3 library/kb/tools/build_connect.py.
"""
import argparse, datetime as dt, glob, hashlib, html, json, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import KB, dump  # noqa: E402

REVIEW = os.path.join(KB, 'review')
QUEUE = os.path.join(REVIEW, 'funding-queue.json')
SNAP = os.path.join(REVIEW, 'funding-snapshots.json')
REPORT = os.path.join(REVIEW, 'FUNDING-REVIEW.md')
HEADERS = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15 IPN-funding-check',
           'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,application/pdf;q=0.8,*/*;q=0.5', 'Accept-Language': 'en-US,en;q=0.9'}
SHELL = 1500  # fewer visible characters than this: the page builds itself with scripts
SYMBOL = {'USD': '$', 'GBP': '£', 'EUR': '€', 'CAD': '$', 'AUD': '$'}
MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
MONEY = re.compile(r'(?:US\$|C\$|A\$|[$£€])\s?\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?:US\$|C\$|A\$|[$£€])\s?\d+(?:\.\d+)?')
DATE = re.compile(rf'\b(?:(?:{MONTHS})\s+\d{{1,2}},\s+\d{{4}}|\d{{1,2}}\s+(?:{MONTHS})\s+\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}})\b')
PERCENT = re.compile(r'\b\d{1,3}(?:\.\d+)?\s?(?:%|percent)')


def load(path, default):
    return json.load(open(path)) if os.path.exists(path) else default


def funding_files():
    """Each funding record with the file it lives in."""
    out = []
    for f in sorted(glob.glob(os.path.join(KB, 'records', '**', '*.json'), recursive=True)):
        for r in json.load(open(f)):
            if isinstance(r, dict) and r.get('type') == 'funding':
                out.append((f, r))
    return out


def text_of(page):
    """Visible words of an HTML page, one space between them."""
    page = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', ' ', page)
    page = re.sub(r'(?s)<[^>]+>', ' ', page)
    return re.sub(r'\s+', ' ', html.unescape(page)).strip()


def saved(folder, rid):
    """A page saved for this record: .html is read as a page, .txt as its visible words (as a browser copies them)."""
    base = os.path.join(folder, rid.replace(':', '_'))
    if os.path.exists(base + '.txt'):
        return re.sub(r'\s+', ' ', open(base + '.txt', encoding='utf-8').read()).strip()
    if os.path.exists(base + '.html'):
        return text_of(open(base + '.html', encoding='utf-8').read())
    return None


def fetch(url, offline, rid, pages=None):
    """(status, text or None, pdf hash or None). --offline reads only saved pages (a missing one counts as
    unreachable); --pages uses a saved page when there is one and the web otherwise, for sites that refuse
    automated reading or build their pages with scripts. A PDF is not read: its bytes are hashed, so a person
    is asked to read it only when it changes."""
    for folder in (offline, pages):
        if folder:
            t = saved(folder, rid)
            if t is not None:
                return 200, t, None
    if offline:
        return 404, None, None
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=25) as resp:
            body = resp.read(8_000_000)
            if body[:5] == b'%PDF-':
                return resp.status, None, hashlib.sha256(body).hexdigest()[:16]
            return resp.status, text_of(body.decode(resp.headers.get_content_charset() or 'utf-8', 'replace')), None
    except Exception as e:  # noqa: BLE001 - any failure to read the page is a finding, not a crash
        return (getattr(e, 'code', None) or 0), None, None


def facts(text):
    """The figures a funding page turns on: money amounts, dates and percentages, normalized and sorted."""
    norm = lambda s: re.sub(r'\s+', '', s.replace('US$', '$'))
    return {'money': sorted({norm(m) for m in MONEY.findall(text)}),
            'dates': sorted(set(DATE.findall(text))),
            'percents': sorted({re.sub(r'\s?percent', '%', p).replace(' ', '') for p in PERCENT.findall(text)})}


def amount_strings(rec):
    """How the record's own amounts would be written on its page."""
    a = rec.get('amount') or {}
    out = []
    for v in (a.get('low'), a.get('high')):
        if v is None:
            continue
        n = f'{v:,.2f}'.rstrip('0').rstrip('.') if v != int(v) else f'{int(v):,}'
        out.append(n)
    return out


def check(args):
    queue, snaps = load(QUEUE, []), load(SNAP, {})
    opened = {(q['record'], q['kind']) for q in queue if q['status'] == 'open'}
    today = args.today
    new_items = 0
    for f, r in funding_files():
        if args.only and r['id'] != args.only:
            continue
        status, text, pdf = fetch(r['url'], args.offline, r['id'], args.pages)
        found = facts(text) if text else None
        digest = hashlib.sha256(text.encode()).hexdigest()[:16] if text else pdf
        old = snaps.get(r['id'])
        problems = []
        if pdf:
            if not old:
                snaps[r['id']] = {'url': r['url'], 'hash': pdf, 'facts': None, 'approved': today, 'baseline': True}
            elif old.get('hash') != pdf:
                problems.append(('pdf', 'The PDF changed since the last approval; read it to confirm the amounts and dates.', {}))
        elif text is None and status in (401, 403, 429):
            problems.append(('blocked', f'The site refuses automated reading (status {status}). Check the page in a browser, or save its text with --pages.', {}))
        elif text is not None and len(text) < SHELL:
            problems.append(('needs_browser', 'The page builds itself with scripts, so its figures could not be read. Check it in a browser, or save its text with --pages.', {}))
        elif text is None:
            problems.append(('unreachable', f'The page did not load (status {status or "no answer"}); it may have moved.', {}))
        else:
            missing = [s for s in amount_strings(r) if s not in text]
            if missing:
                problems.append(('amount_missing', 'The record\'s amount no longer appears on its page: ' + ', '.join(missing) + '.',
                                 {'missing': missing}))
            if old and old.get('facts'):
                diff = {k: {'added': [x for x in found[k] if x not in old['facts'][k]],
                            'removed': [x for x in old['facts'][k] if x not in found[k]]} for k in found}
                diff = {k: v for k, v in diff.items() if v['added'] or v['removed']}
                if diff:
                    problems.append(('figures_changed', 'Amounts, dates or percentages on the page changed since the last approval.', diff))
                elif old.get('hash') != digest:
                    problems.append(('text_changed', 'The wording changed but no amount, date or percentage did; a quick read is enough.', {}))
            elif not old:
                snaps[r['id']] = {'url': r['url'], 'hash': digest, 'facts': found, 'approved': today, 'baseline': True}
        for kind, why, detail in problems:
            if (r['id'], kind) in opened:
                continue
            queue.append({'item': f'{len(queue) + 1:04d}', 'record': r['id'], 'name': r['name'], 'url': r['url'], 'kind': kind,
                          'why': why, 'detail': detail, 'status': 'open', 'opened': today,
                          'seen': {'hash': digest, 'facts': found}})
            new_items += 1
    dump(queue, QUEUE)
    dump(snaps, SNAP)
    report(queue)
    print(f'funding watch    {len(funding_files())} records checked | {new_items} new review items | '
          f'{sum(q["status"] == "open" for q in queue)} open')


def find_item(queue, item):
    q = next((q for q in queue if q['item'] == item), None)
    if not q:
        sys.exit(f'no review item {item}')
    if q['status'] != 'open':
        sys.exit(f'review item {item} is already {q["status"]}')
    return q


def edit_record(rid, change):
    for f, r in funding_files():
        if r['id'] == rid:
            data = json.load(open(f))
            for x in data:
                if x['id'] == rid:
                    change(x)
            dump(data, f)
            return
    sys.exit(f'no funding record {rid}')


def close(args, status):
    queue, snaps = load(QUEUE, []), load(SNAP, {})
    q = find_item(queue, args.item)
    q.update(status=status, closed=args.today, note=args.note or '')
    if status == 'approved':
        seen = q.get('seen') or {}
        if seen.get('hash') is not None:
            snaps[q['record']] = {'url': q['url'], 'hash': seen['hash'], 'facts': seen['facts'], 'approved': args.today}

        def ok(x):
            x['checked'] = args.today
            x.pop('held', None)
        edit_record(q['record'], ok)
        # Approving one item settles the record: close its other open items too.
        for other in queue:
            if other['record'] == q['record'] and other['status'] == 'open':
                other.update(status='approved', closed=args.today, note='settled with item ' + q['item'])
    else:
        edit_record(q['record'], lambda x: x.update(held=True))
    dump(queue, QUEUE)
    dump(snaps, SNAP)
    report(queue)
    print(f'{q["item"]} {status}: {q["record"]}. Rebuild to update the page: python3 library/kb/tools/build_connect.py')


REQUIRED = ('id', 'name', 'place', 'kind', 'url', 'covers', 'sources')


def draft(args):
    rec = json.load(open(args.file)) if args.file != '-' else json.load(sys.stdin)
    missing = [k for k in REQUIRED if not rec.get(k)]
    if missing:
        sys.exit('a funding draft needs ' + ', '.join(missing))
    if not rec['id'].startswith('funding:') or rec['id'].split(':')[1] != rec['place'].split(':')[1]:
        sys.exit('the id must be funding:<place>:<slug>, with the same place as "place"')
    if any(r['id'] == rec['id'] for _, r in funding_files()):
        sys.exit(f'{rec["id"]} already exists')
    rec.update(type='funding', held=True, checked=args.today)
    place = rec['place'].split(':')[1]
    folder = os.path.join(KB, 'records', *place.split('-', 1)) if '-' in place and place.split('-')[0] in ('us', 'ca') else os.path.join(KB, 'records', place)
    path = os.path.join(folder, 'funding.json')
    data = load(path, [])
    data.append(rec)
    dump(data, path)
    queue = load(QUEUE, [])
    queue.append({'item': f'{len(queue) + 1:04d}', 'record': rec['id'], 'name': rec['name'], 'url': rec['url'], 'kind': 'new',
                  'why': 'New funding drafted by research; confirm it against its source before members see it.', 'detail': {},
                  'status': 'open', 'opened': args.today, 'seen': {}})
    dump(queue, QUEUE)
    report(queue)
    print(f'{rec["id"]} added as a held draft (item {queue[-1]["item"]}). Validate and rebuild: python3 library/kb/tools/build_connect.py')


KIND_ORDER = ['unreachable', 'amount_missing', 'figures_changed', 'new', 'pdf', 'blocked', 'needs_browser', 'text_changed']


def report(queue):
    open_ = sorted((q for q in queue if q['status'] == 'open'), key=lambda q: (KIND_ORDER.index(q['kind']), q['item']))
    L = ['# Funding review queue', '',
         'Made by `library/kb/tools/connect/funding_watch.py`. Each item is a funding record whose page changed, or a new draft. '
         'Read the page, then approve (the record is right as it stands or after you fix it) or hold (members stop seeing it).', '',
         f'{len(open_)} open item(s).', '']
    if open_:
        L += ['| Item | Record | What to check | Opened |', '| --- | --- | --- | --- |']
        for q in open_:
            d = q.get('detail') or {}
            extra = '; '.join(f'{k}: +{", ".join(v["added"]) or "none"} / -{", ".join(v["removed"]) or "none"}' for k, v in d.items() if isinstance(v, dict))
            L.append(f'| {q["item"]} | [{q["name"]}]({q["url"]}) | {q["why"]}{(" " + extra) if extra else ""} | {q["opened"]} |')
    os.makedirs(REVIEW, exist_ok=True)
    open(REPORT, 'w').write('\n'.join(L) + '\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--today', default=dt.date.today().isoformat())
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check'); c.add_argument('--offline'); c.add_argument('--pages'); c.add_argument('--only')
    sub.add_parser('queue')
    for name in ('approve', 'hold'):
        p = sub.add_parser(name); p.add_argument('item'); p.add_argument('--note')
    d = sub.add_parser('draft'); d.add_argument('file')
    args = ap.parse_args(argv)
    if args.cmd == 'check':
        check(args)
    elif args.cmd == 'queue':
        report(load(QUEUE, []))
        print(open(REPORT).read())
    elif args.cmd in ('approve', 'hold'):
        close(args, 'approved' if args.cmd == 'approve' else 'held')
    else:
        draft(args)


if __name__ == '__main__':
    main()
