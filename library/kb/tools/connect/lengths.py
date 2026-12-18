"""Typical lengths for degree steps that have none, by the level of the degree and the place's system.

Only fills a degree step with no typicalTime and no length of its own, and only where an official or
program source gives the usual length for that level there. Every entry cites its sources and says it is
the usual length for the level. Steps it can't source stay "length varies".

Run after tuition.py (it reads each step's tuitionLevel)."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from common import KB, dump

CHECKED = '2026-12-18'
NEW_SOURCES = {
    'us': [{'id': 'source:us:bls-ooh-glossary', 'kind': 'agency_page', 'publisher': 'U.S. Bureau of Labor Statistics',
            'name': "BLS Occupational Outlook Handbook glossary: education levels (associate's at least 2 years, bachelor's at least 4, master's 1 or 2 beyond a bachelor's)",
            'url': 'https://www.bls.gov/ooh/about/glossary.htm'}],
    'ca': [{'id': 'source:ca:ubc-mn-np', 'kind': 'agency_page', 'publisher': 'University of British Columbia',
            'name': 'UBC Graduate School: Master of Nursing, Nurse Practitioner (a two-year full-time program)',
            'url': 'https://www.grad.ubc.ca/prospective-students/graduate-degree-programs/master-of-nursing-nurse-practitioner'},
           {'id': 'source:ca:umanitoba-mn-np', 'kind': 'agency_page', 'publisher': 'University of Manitoba',
            'name': 'University of Manitoba: Master of Nursing, Nurse Practitioner stream (2 years full-time, 4 part-time)',
            'url': 'https://umanitoba.ca/graduate-studies/admissions/programs-of-study/nursing-nurse-practitioner-mn'}],
    'us_extra': [{'id': 'source:us:ciis-psychedelic-certificate', 'kind': 'agency_page', 'publisher': 'California Institute of Integral Studies',
            'name': 'CIIS: Certificate in Psychedelic-Assisted Therapies and Research (12 months, 140-150 hours of instruction)',
            'url': 'https://www.ciis.edu/continuing-education/center-for-psychedelic-therapies-and-research/about-the-certificate'}],
    'mx': [{'id': 'source:mx:sep-glosario-superior', 'kind': 'agency_page', 'publisher': 'Secretaría de Educación Pública',
            'name': 'SEP: glossary of higher education terms, 2025-2026 (a licenciatura lasts four to six years)',
            'url': 'https://f911.sep.gob.mx/2025-2026/Documento/Glosarios/Glosario_S.pdf'}],
}
EHEA = {'at', 'be', 'bg', 'ch', 'cy', 'cz', 'de', 'dk', 'ee', 'es', 'eu', 'fi', 'fr', 'gr', 'hr', 'hu', 'ie', 'it', 'lt', 'lu',
        'lv', 'mt', 'nl', 'pl', 'pt', 'ro', 'se', 'si', 'sk'}
S = lambda *ids: [{'source': i} for i in ids]
BLS, CACREP, NP_US = S('source:us:bls-ooh-glossary'), S('source:us:cacrep-2024-standards', 'source:us:bu-mhcbm-2025'), S('source:us:rochester-np-masters')
EHEA_SRC = S('source:world:ehea-qualifications-frameworks', 'source:world:ec-ects-year')
NOTE = 'The usual length for this level of degree here, full-time.'

# World steps whose length a source states outright (not by degree level). Each entry: (low, high, unit, sources, note).
WORLD = {
    'requirement:world:forensic-lab-training': (1, 12, 'months', S('source:world:bls-forensic', 'source:us:bls-ooh-glossary'),
        'Moderate-term on-the-job training: more than a month and up to a year.'),
    'requirement:world:nonprofit-leadership': (0, 5, 'years', S('source:world:bls-service-managers', 'source:us:bls-ooh-glossary'),
        'Usually less than five years of related work experience.'),
    'requirement:world:production-experience': (0, 5, 'years', S('source:world:bls-producers', 'source:us:bls-ooh-glossary'),
        'Usually less than five years of related work experience.'),
    'requirement:world:teaching-experience': (5, 5, 'years', S('source:world:bls-instructional-coordinators', 'source:us:bls-ooh-glossary'),
        'Usually five years or more of related work experience.'),
    'requirement:world:cdm-experience': (2, 4, 'years', S('source:world:scdm-ccdm-handbook'),
        "Two years with a bachelor's, three with an associate's, four with no degree."),
    'requirement:world:hb-training': (2, 2, 'years', S('source:world:gtt-info-pack'), 'At least two years.'),
    'requirement:world:spiritual-direction-formation': (0.75, 3, 'years', S('source:world:sdi-portrait'), 'Usually nine months to three years.'),
    'requirement:world:pharmacy-tech-training': (1, 2, 'years', S('source:world:bls-pharmacy-technicians', 'source:us:bls-ooh-glossary'),
        "Certificate programs usually take a year or less; some lead to a two-year associate's degree."),
    'requirement:world:psychedelic-therapy-training': (12, 12, 'months', S('source:us:ciis-psychedelic-certificate'),
        'A leading university certificate takes 12 months (about 150 hours of instruction); other trainings vary.'),
}
# Steps with no set length of their own: built up alongside the other steps.
ALONGSIDE = {'requirement:world:organizing-experience', 'requirement:world:event-volunteer-training',
             'requirement:world:own-practice-experience', 'requirement:world:policy-experience',
             'requirement:world:schedule-i-authority', 'requirement:world:controlled-substance-handling'}


def entry(low, high, sources, note=NOTE, places=None):
    e = {'low': low, 'high': high, 'unit': 'years', 'fullTime': True, 'sources': sources, 'note': note}
    if places:
        e['places'] = places
    return e


SKIP = {'requirement:world:ot-degree', 'requirement:world:chaplain-education', 'requirement:world:advanced-science-degree'}  # level differs by system


def rule(q, region):
    """The typicalTime entry for a degree step in this system, or None."""
    if q['id'] in SKIP:
        return None
    lv = [l for l in q.get('tuitionLevel') or [] if l not in ('secondary', 'professional')]
    text = q['name']
    if not lv:
        return None
    ects = re.search(r'(\d{3}) ECTS', text)
    if ects and region in ('ehea', 'eu'):
        y = int(ects.group(1)) / 60
        return entry(y, y, S('source:world:ec-ects-year'), 'Its credits at 60 ECTS a year, full-time.')
    if region == 'us':
        lo = lv[0]
        if lo == 'associate':
            return entry(2, 4 if 'bachelors' in lv else 2, BLS)
        if lo == 'bachelors':
            return entry(4, 4, BLS)
        if re.search(r'nurse practitioner|advanced practice|aprn|cnp', text.lower() + q['id']):
            return entry(2, 3, NP_US)
        if re.search(r'\b60\b', text):
            return entry(2, 3, CACREP, 'About two years full-time for a 60-credit master\'s, longer part-time.')
        if (re.search(r'master', text.lower()) or (q['place'] == 'place:world' and re.search(r"master", (q.get('summary') or '').lower()) and 'doctor' not in text.lower()) or q['id'].endswith(('-masters', 'lsatp-degree', 'lat-degree'))):
            return entry(1, 2, BLS, "The usual length of a master's beyond a bachelor's, full-time.")
        return None
    if region == 'ca':
        if lv == ['graduate'] and re.search(r'nurse practitioner|np-program|ipssm', text.lower() + q['id']):
            return entry(2, 2, S('source:ca:ubc-mn-np', 'source:ca:umanitoba-mn-np'))
        if lv == ['graduate'] and 'psychology' in text.lower():
            return entry(2, 2, S('source:ca:tmu-clinical-psych'), "A master's in clinical psychology usually takes two years; a doctorate takes longer.")
        return None
    if region in ('ehea', 'eu'):
        if lv == ['bachelors']:
            return entry(3, 4, EHEA_SRC)
        if lv == ['graduate']:
            return entry(1.5, 2, EHEA_SRC, "The usual length of a master's (second cycle, 90 to 120 credits), full-time.")
        if lv == ['bachelors', 'graduate']:
            return entry(4.5, 6, EHEA_SRC, "A bachelor's and a master's together (270 to 360 credits), full-time.")
        return None
    if region == 'gb' and lv == ['bachelors']:
        return entry(3, 3, S('source:gb:qaa-fheq-2024'), "The usual length of a bachelor's degree in England, Wales and Northern Ireland, full-time.")
    if region == 'au':
        if lv == ['bachelors']:
            return entry(3, 4, S('source:au:qld-qualifications'))
        if lv == ['graduate'] and re.search(r'master', (text + ' ' + (q.get('summary') or '')).lower()):
            return entry(1, 2, S('source:au:studyaustralia-postgraduate'), "The usual length of a master's, full-time.")
        return None
    if region == 'mx' and lv == ['bachelors']:
        return entry(4, 6, S('source:mx:sep-glosario-superior'))
    return None


def region_of(place):
    p = place.split(':')[1]
    if p == 'us' or p.startswith('us-'):
        return 'us'
    if p == 'ca' or p.startswith('ca-'):
        return 'ca'
    if p in EHEA:
        return 'ehea'
    return p


def main():
    for country, srcs in NEW_SOURCES.items():
        country = country.replace('_extra', '')
        path = os.path.join(KB, 'records', country, 'time-sources.json')
        data = json.load(open(path)) if os.path.exists(path) else []
        have = {s['id'] for s in data}
        for s in srcs:
            if s['id'] not in have:
                data.append(dict(s, type='source', tier='primary', place=f'place:{country}', retrieved=CHECKED))
        dump(data, path)
    n = 0
    for root, _, files in os.walk(os.path.join(KB, 'records')):
        for fn in sorted(files):
            if not fn.endswith('.json'):
                continue
            path = os.path.join(root, fn)
            data = json.load(open(path)); changed = False
            for q in data:
                if q.get('id') in WORLD and not q.get('typicalTime'):
                    lo, hi, unit, src, note = WORLD[q['id']]
                    q['typicalTime'] = [{'low': lo, 'high': hi, 'unit': unit, 'sources': src, 'note': note}]; changed = True; n += 1
                if q.get('id') in ALONGSIDE and q.get('timing') != 'alongside':
                    q['timing'] = 'alongside'; changed = True
                if q.get('type') != 'requirement' or q.get('kind') != 'degree' or q.get('typicalTime') \
                        or (q.get('quantity') or {}).get('unit') in ('years', 'months'):
                    continue
                if q['place'] == 'place:world':
                    # A world step gets one entry per system that has a source for its level.
                    es = [dict(e, places=[pl]) for pl, reg in (('place:us', 'us'), ('place:eu', 'eu'), ('place:gb', 'gb'), ('place:au', 'au'), ('place:mx', 'mx'))
                          for e in [rule(q, reg)] if e]
                else:
                    e = rule(q, region_of(q['place']))
                    es = [e] if e else []
                if es:
                    q['typicalTime'] = es; changed = True; n += 1
            if changed:
                dump(data, path)
    print(n, 'degree steps given a typical length')


if __name__ == '__main__':
    main()
