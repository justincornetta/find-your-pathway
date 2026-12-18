"""School costs: typical yearly tuition by degree level and place, and which level each degree step is.

Writes records/<country>/tuition.json (tuition records and their sources) and sets `tuitionLevel` on every
degree requirement, so the engine can put a school cost on degree steps. Figures come only from official
statistics or government fee rules. Places without a record show "tuition not recorded yet".

Levels: associate, bachelors, graduate (master's and research doctorates), professional (medicine,
pharmacy, law, professional psychology doctorates; no averages are published for these, so they stay
unrecorded), secondary (a high school diploma: no school cost)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import KB, dump

CHECKED = '2026-12-18'

SOURCES = [
    {'id': 'source:us:nces-digest-330-10', 'kind': 'dataset', 'place': 'place:us', 'publisher': 'National Center for Education Statistics',
     'name': 'NCES Digest of Education Statistics 2024, table 330.10: average undergraduate tuition and fees, by level and control of institution, through 2023-24',
     'url': 'https://nces.ed.gov/programs/digest/d24/tables/dt24_330.10.asp'},
    {'id': 'source:us:nces-digest-330-50', 'kind': 'dataset', 'place': 'place:us', 'publisher': 'National Center for Education Statistics',
     'name': 'NCES Digest of Education Statistics 2022, table 330.50: average graduate tuition and required fees, by control of institution, through 2021-22',
     'url': 'https://nces.ed.gov/programs/digest/d22/tables/dt22_330.50.asp'},
    {'id': 'source:ca:statcan-tuition-2025', 'kind': 'dataset', 'place': 'place:ca', 'publisher': 'Statistics Canada',
     'name': 'Statistics Canada, The Daily: Tuition in Canada, 2025/2026 (average tuition for full-time Canadian students)',
     'url': 'https://www150.statcan.gc.ca/n1/daily-quotidien/250910/dq250910d-eng.htm'},
    {'id': 'source:gb:student-finance-tuition-loan', 'kind': 'agency_page', 'place': 'place:gb', 'publisher': 'GOV.UK',
     'name': 'GOV.UK: Student finance for new full-time undergraduates (Tuition Fee Loan up to the full fee, 2025 to 2027)',
     'url': 'https://www.gov.uk/student-finance/new-fulltime-students'},
]
for s in SOURCES:
    s.update({'type': 'source', 'tier': 'primary', 'retrieved': CHECKED})

T = lambda id_, place, level, low, high, cur, year, basis, src, name: {
    'id': id_, 'type': 'tuition', 'name': name, 'place': place, 'level': level, 'low': low, 'high': high,
    'currency': cur, 'per': 'year', 'year': year, 'basis': basis, 'checked': CHECKED, 'sources': [{'source': src}]}

TUITION = [
    T('tuition:us:associate', 'place:us', 'associate', 3670, 20772, 'USD', '2023-24',
      'Average yearly tuition and required fees at 2-year colleges: public (in-district) to private nonprofit.',
      'source:us:nces-digest-330-10', 'Associate degree tuition, United States'),
    T('tuition:us:bachelors', 'place:us', 'bachelors', 9872, 39408, 'USD', '2023-24',
      'Average yearly tuition and required fees at 4-year colleges: public (in-state) to private nonprofit.',
      'source:us:nces-digest-330-10', "Bachelor's degree tuition, United States"),
    T('tuition:us:graduate', 'place:us', 'graduate', 12596, 29931, 'USD', '2021-22',
      "Average yearly graduate tuition and required fees: public (in-state) to private nonprofit. Excludes professional doctorates such as medicine and law.",
      'source:us:nces-digest-330-50', 'Graduate degree tuition, United States'),
    T('tuition:ca:bachelors', 'place:ca', 'bachelors', 7734, 7734, 'CAD', '2025-26',
      'Average yearly tuition for full-time Canadian undergraduates; it ranges from about $3,700 (Newfoundland and Labrador) to about $10,000 by province.',
      'source:ca:statcan-tuition-2025', "Bachelor's degree tuition, Canada"),
    T('tuition:ca:graduate', 'place:ca', 'graduate', 7978, 7978, 'CAD', '2025-26',
      'Average yearly tuition for full-time Canadian graduate students; it ranges from about $4,100 (Newfoundland and Labrador) to about $11,200 (British Columbia) by province.',
      'source:ca:statcan-tuition-2025', 'Graduate degree tuition, Canada'),
    T('tuition:gb:bachelors', 'place:gb', 'bachelors', 9790, 9790, 'GBP', '2026-27',
      'The most a university in England can charge a home undergraduate each year, and the Tuition Fee Loan that covers it. Scotland, Wales and Northern Ireland set their own fees.',
      'source:gb:student-finance-tuition-loan', "Bachelor's degree tuition, England"),
]

# Degree steps whose level the wording alone doesn't settle.
OVERRIDE = {
    'requirement:world:medical-degree': ['professional'],
    'requirement:world:pharmacy-degree': ['professional'],
    'requirement:world:law-degree': ['professional'],
    'requirement:us:aba-jd': ['professional'],
    'requirement:world:psychology-doctorate': ['professional'],
    'requirement:world:ot-degree': ['graduate'],
    'requirement:world:pa-program': ['graduate'],
    'requirement:world:chaplain-education': ['graduate'],
    'requirement:world:advanced-science-degree': ['graduate'],
    'requirement:world:nursing-degree': ['associate', 'bachelors'],
    'requirement:world:lab-degree': ['associate', 'bachelors'],
    'requirement:us-nm:ladac-degree': ['associate', 'bachelors', 'graduate'],
    'requirement:eu:europsy-education': ['bachelors', 'graduate'],
    'requirement:be:clinical-psych-master': ['bachelors', 'graduate'],
    'requirement:se:psych-degree': ['bachelors', 'graduate'],
    'requirement:cy:applied-masters': ['bachelors', 'graduate'],
    'requirement:bs:psy-qualification': ['graduate'],
}


def level(q):
    if q['id'] in OVERRIDE:
        return OVERRIDE[q['id']]
    t = q['name'].lower()
    if re.search(r'high school|diploma or equivalent', t):
        return ['secondary']
    if re.search(r"bachelor'?s and master'?s", t):
        return ['bachelors', 'graduate']
    if re.search(r'master|(?<!under)graduate|doctor|ph\.?d|nurse practitioner|advanced practice', t):
        return ['graduate']
    return ['bachelors']


def main():
    old = os.path.join(KB, 'records', 'world', 'tuition.json')
    if os.path.exists(old):
        os.remove(old)
    by = {}
    for r in SOURCES + TUITION:
        by.setdefault(r['place'].split(':')[1], []).append(r)
    for place, recs in by.items():
        dump(recs, os.path.join(KB, 'records', place, 'tuition.json'))
    n = 0
    for root, _, files in os.walk(os.path.join(KB, 'records')):
        for fn in sorted(files):
            if not fn.endswith('.json'):
                continue
            path = os.path.join(root, fn)
            data = json.load(open(path)); changed = False
            for q in data:
                if q.get('type') == 'requirement' and q.get('kind') == 'degree':
                    lv = level(q)
                    if q.get('tuitionLevel') != lv:
                        q['tuitionLevel'] = lv; changed = True
                    n += 1
            if changed:
                dump(data, path)
    print(len(TUITION), 'tuition records;', n, 'degree steps tagged with a level')


if __name__ == '__main__':
    main()
