"""The six sample breakdowns for sign-off, written to library/kb/samples/ from the engine as it is now.
The pipeline rebuilds them, so they always match the knowledge base."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.dirname(__file__))
from common import KB
import engine

TODAY = '2026-12-18'
SAMPLES = [
    ('1-psilocybin-facilitator-oregon', 'role:world:psilocybin-facilitator', 'place:us-or', [('high_school', '')]),
    ('2-clinical-research-coordinator-australia', 'role:world:clinical-research-coordinator', 'place:au', [('bachelors', 'biomedical-science')]),
    ('3-counselor-colorado', 'role:world:mental-health-counselor', 'place:us-co', [('bachelors', 'psychology')]),
    ('4-drug-policy-attorney-california', 'role:world:drug-policy-attorney', 'place:us-ca', [('bachelors', 'political-science')]),
    ('5-psychedelic-researcher-united-kingdom', 'role:world:psychedelic-researcher', 'place:gb', [('masters', 'neuroscience')]),
    ('6-harm-reduction-educator-vermont', 'role:world:harm-reduction-educator', 'place:us-vt', []),
]


def main():
    kb = engine.load()
    for name, role, place, degrees in SAMPLES:
        md = engine.to_markdown(engine.breakdown(kb, role, place, degrees, (), TODAY))
        open(os.path.join(KB, 'samples', name + '.md'), 'w').write(md)
    print(len(SAMPLES), 'sample breakdowns')


if __name__ == '__main__':
    main()
