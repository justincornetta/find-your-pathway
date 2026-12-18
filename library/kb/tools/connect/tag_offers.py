"""Tag existing vetted organizations with the project types their kind of work supplies:
research centers -> research team projects; clinics -> practicum or shadowing sites;
drug developers -> regulatory, safety or quality projects. Keeps any offers already set."""
import json, glob, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import KB, dump
PHARMA = {'role:world:' + x for x in ['drug-development-scientist', 'regulatory-affairs-specialist', 'clinical-research-associate',
          'pharmacovigilance-specialist', 'formulation-scientist', 'process-chemist', 'gmp-quality-specialist', 'medicinal-chemist']}
RULE = lambda o: (['projecttype:world:research-team-project'] if o.get('kind') in ('research', 'research_center') else []) + \
                 (['projecttype:world:clinical-practicum-site'] if o.get('kind') == 'clinic' else []) + \
                 (['projecttype:world:regulatory-quality-project'] if o.get('kind') == 'company' and set(o.get('relatedTo') or []) & PHARMA else [])
n = 0
for f in glob.glob(os.path.join(KB, 'records', '**', '*.json'), recursive=True):
    data = json.load(open(f)); changed = False
    for o in data:
        # Organizations that serve other countries keep only the offers chosen for them by hand.
        if o.get('type') != 'organization' or not o.get('psychedelic') or o.get('serves'):
            continue
        add = set(RULE(o)) - set(o.get('offers') or [])
        if add:
            o['offers'] = sorted(set(o.get('offers') or []) | add); changed = True; n += 1
    if changed:
        dump(data, f)
print(n, 'organizations tagged')
