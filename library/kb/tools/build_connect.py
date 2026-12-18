"""Rebuild everything IPN Connect adds to Find Your Pathway, in order, from the repo root or anywhere:

    python3 library/kb/tools/build_connect.py           build
    python3 library/kb/tools/build_connect.py --check   build, then run every check

Steps (each is a script in tools/connect/ or explorer/src/ and can run on its own):
  1. project_types   kinds of hands-on experience, worked back from every route's experience requirements
  2. organizations   organizations added for IPN Connect, with offers and serves; offers on existing ones
  3. tag_offers      research centers, clinics and drug developers get the experience their work supplies
  4. tuition         typical yearly tuition by level and place; each degree step gets its level
     lengths         sourced typical lengths for degree steps that have none, by level and system
  5. validate        validate_kb.py --write-format puts every record file in house format
  6. feed            explorer/data/listings-source.json -> explorer/listings.json
  7. wanted          projects wanted for every country -> explorer/wanted.json and PROJECTS-WANTED.md
  8. samples         the six sample breakdowns for sign-off -> library/kb/samples/
  9. explorer        engine.json, kb.json organizations and counts, index.html

--check then runs the tests, the validator, the Python/JavaScript engine parity check, a syntax check of
every script in the built page, and a second build
to prove the build gives the same files when nothing changed.
"""
import glob, hashlib, json, os, random, subprocess, sys, tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
KB = os.path.dirname(TOOLS)
REPO = os.path.dirname(os.path.dirname(KB))
PY = sys.executable
STEPS = [
    ('project types', [os.path.join(TOOLS, 'connect', 'project_types.py')]),
    ('organizations', [os.path.join(TOOLS, 'connect', 'organizations.py')]),
    ('tag offers', [os.path.join(TOOLS, 'connect', 'tag_offers.py')]),
    ('tuition', [os.path.join(TOOLS, 'connect', 'tuition.py')]),
    ('degree lengths', [os.path.join(TOOLS, 'connect', 'lengths.py')]),
    ('house format', [os.path.join(TOOLS, 'validate_kb.py'), '--write-format']),
    ('feed', [os.path.join(TOOLS, 'connect', 'feed.py')]),
    ('projects wanted', [os.path.join(TOOLS, 'connect', 'wanted.py')]),
    ('samples', [os.path.join(TOOLS, 'connect', 'samples.py')]),
    ('explorer', [os.path.join(REPO, 'explorer', 'src', 'build.py')]),
]
OUTPUTS = ['explorer/engine.json', 'explorer/kb.json', 'explorer/index.html', 'explorer/listings.json',
           'explorer/wanted.json', 'library/kb/PROJECTS-WANTED.md'] + [f'library/kb/samples/{n}' for n in sorted(os.listdir(os.path.join(KB, 'samples')))]


def run(name, cmd, quiet=False):
    p = subprocess.run([PY] + cmd if cmd[0].endswith('.py') else cmd, cwd=KB, capture_output=True, text=True)
    out = (p.stdout + p.stderr).strip().splitlines()
    if not quiet or p.returncode:
        print(f'{name:16} {out[-1] if out else ""}')
    if p.returncode:
        print('\n'.join(out[-20:]))
        sys.exit(f'{name} failed')
    return out


def fingerprint():
    h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(KB, 'records', '**', '*.json'), recursive=True)) + [os.path.join(REPO, o) for o in OUTPUTS]:
        h.update(f.encode()); h.update(open(f, 'rb').read())
    return h.hexdigest()


def parity():
    sys.path.insert(0, TOOLS)
    import engine
    kb = engine.load(); R = kb['records']
    roles = sorted(k for k in R if k.startswith('role:'))
    creds = sorted(k for k in R if k.startswith('credential:'))
    places = ['place:us-or', 'place:us-co', 'place:us-nj', 'place:us-vt', 'place:us-ca', 'place:au', 'place:gb', 'place:de',
              'place:ca-on', 'place:ca-sk', 'place:mx', 'place:nl', 'place:us', 'place:world']
    random.seed(7)
    cases = []
    for ro in roles:
        for pl in places:
            deg = random.choice([[], [['high_school', '']], [['bachelors', 'psychology']], [['masters', 'counseling']], [['doctorate', 'neuroscience']]])
            holds = random.sample(creds, 2) if random.random() < 0.15 else []
            cases.append({'role': ro, 'place': pl, 'degrees': deg, 'holds': holds, 'today': '2026-12-08',
                          'out': engine.breakdown(kb, ro, pl, [tuple(d) for d in deg], holds, '2026-12-08')})
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
        json.dump(cases, f)
    run('engine parity', ['node', os.path.join(REPO, 'explorer', 'src', 'parity.js'), f.name])
    os.unlink(f.name)


def page_scripts():
    """Every script in the built page must parse; one syntax error stops the whole page."""
    import re
    page = open(os.path.join(REPO, 'explorer', 'index.html')).read()
    bad = []
    for i, code in enumerate(re.findall(r'<script>(.*?)</script>', page, re.S)):
        with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
            f.write(code)
        p = subprocess.run(['node', '--check', f.name], capture_output=True, text=True)
        os.unlink(f.name)
        if p.returncode:
            bad.append(f'script {i}: ' + p.stderr.strip().splitlines()[-1])
    print(f'{"page scripts":16} {"all parse" if not bad else "; ".join(bad)}')
    if bad:
        sys.exit('page scripts failed')


def main():
    for name, cmd in STEPS:
        run(name, cmd)
    if '--check' in sys.argv:
        run('tests', [os.path.join(KB, 'tests', 'run_tests.py')])
        run('validator', [os.path.join(TOOLS, 'validate_kb.py')])
        parity()
        page_scripts()
        before = fingerprint()
        for name, cmd in STEPS:
            run(name, cmd, quiet=True)
        same = fingerprint() == before
        print(f'{"rebuild":16} {"same files" if same else "CHANGED: the build is not repeatable"}')
        if not same:
            sys.exit(1)


if __name__ == '__main__':
    main()
