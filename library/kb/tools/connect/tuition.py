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

EU = [
    ('fr', 'source:fr:mesr-droits-2026', 'Ministère de l\'Enseignement supérieur et de la Recherche', "Montant des droits de scolarité au titre de l'année universitaire 2026-2027", 'https://www.enseignementsup-recherche.gouv.fr/sites/default/files/2026-06/montant-des-droits-de-scolarit-au-titre-de-l-ann-e-universitaire-2026-2027---tablissements-publics-relevant-du-ministre-charg-de-l-enseignement-superi-40672.pdf'),
    ('fr', 'source:fr:service-public-droits-2026', 'Service-Public.fr', "Université : quels sont les montants des frais d'inscription en 2026 ?", 'https://www.service-public.gouv.fr/particuliers/actualites/A17481'),
    ('de', 'source:de:daad-costs', 'DAAD (German Academic Exchange Service)', 'Costs of education and living: tuition fees and the semester contribution', 'https://www.daad.de/en/studying-in-germany/living-in-germany/finances/'),
    ('nl', 'source:nl:rijksoverheid-collegegeld', 'Rijksoverheid', 'Wat is de hoogte van het collegegeld op de hogeschool of de universiteit?', 'https://www.rijksoverheid.nl/documenten/vraag-en-antwoord/hoger-onderwijs/hoogte-van-het-collegegeld-hogeschool-universiteit'),
    ('es', 'source:es:precios-publicos-2024', 'Ministerio de Ciencia, Innovación y Universidades', 'Estadística de Precios Públicos Universitarios, curso 2024-25', 'https://www.ciencia.gob.es/InfoGeneralPortal/documento/63256cff-5dbc-4227-bd8c-a7badb119e9d'),
    ('it', 'source:it:mur-contribuzione-2024', 'Ministero dell\'Università e della Ricerca (Ufficio di Statistica)', 'La contribuzione studentesca negli Atenei e negli Istituti AFAM, a.a. 2024-2025', 'http://ustat.mur.gov.it/media/1353/focus-la-contribuzione-studentesca-negli-atenei-e-negli-istituti-afam-nellanno-accademico-2024-2025.pdf'),
    ('pt', 'source:pt:dges-propinas', 'Direção-Geral do Ensino Superior', 'Propinas: valor máximo e mínimo no ensino superior público, 2025-2026', 'https://www.dges.gov.pt/pt/pagina/propinas?plid=371'),
    ('ie', 'source:ie:hea-free-fees', 'Higher Education Authority', 'Free Fees Initiative and the student contribution charge (2026/27)', 'https://hea.ie/funding-governance-performance/funding/student-finance/course-fees/'),
    ('be', 'source:be:vlaanderen-studiegeld', 'Vlaamse overheid', 'Studiekosten hoger onderwijs (studiegeld)', 'https://www.vlaanderen.be/onderwijs-en-vorming/school-en-studiekosten/studiekosten-hoger-onderwijs'),
    ('at', 'source:at:oesterreich-studienbeitrag', 'oesterreich.gv.at (Austrian federal government)', 'Studienbeitrag an Universitäten', 'https://www.oesterreich.gv.at/de/themen/bildung_und_ausbildung/hochschulen/universitaet/1/2/1/Seite.160366'),
    ('ch', 'source:ch:swissuniversities-fees', 'swissuniversities', 'Tuition fees at universities, academic year 2026-27', 'https://www.swissuniversities.ch/fileadmin/swissuniversities/Dokumente/Lehre/Studiengebuehren/Gesamtgebuehren_Universities.pdf'),
    ('se', 'source:se:studyinsweden-fees', 'Swedish Institute (Study in Sweden)', 'Pursue your bachelor\'s or master\'s degree in Sweden: European students', 'https://studyinsweden.se/pursue-your-bachelors-or-masters-degree-in-sweden-eueea/'),
    ('dk', 'source:dk:studyindenmark-fees', 'Danish Agency for Higher Education and Science (Study in Denmark)', 'Tuition fees and scholarships', 'https://studyindenmark.dk/study-options/tuition-fees-and-scholarships'),
    ('fi', 'source:fi:studyinfinland-fees', 'Finnish National Agency for Education (Study in Finland)', 'Frequently asked questions: tuition fees', 'https://www.studyinfinland.fi/faq'),
    ('pl', 'source:pl:study-gov-fees', 'NAWA, Polish National Agency for Academic Exchange (study.gov.pl)', 'Tuition fees', 'https://study.gov.pl/tuition-fees'),
    ('cz', 'source:cz:studyin-gov', 'Ministry of Education, Youth and Sports (Study in Czechia)', 'Czech education system: tuition', 'https://studyin.gov.cz/plan-your-studies/czech-education-system/'),
    ('sk', 'source:sk:minedu-skolne', 'Ministerstvo školstva, výskumu, vývoja a mládeže SR', 'Školné na vysokých školách v SR', 'https://www.minedu.sk/skolne-na-vysokych-skolach-v-sr/'),
    ('gr', 'source:gr:eurydice-fees', 'Eurydice (European Commission)', 'Greece: national student fees', 'https://eurydice.eacea.ec.europa.eu/countries/greece/national-student-fee'),
    ('cy', 'source:cy:eurydice-funding', 'Eurydice (European Commission)', 'Cyprus: higher education funding', 'https://eurydice.eacea.ec.europa.eu/eurypedia/cyprus/higher-education-funding'),
    ('ee', 'source:ee:eurydice-funding', 'Eurydice (European Commission)', 'Estonia: higher education funding', 'https://eurydice.eacea.ec.europa.eu/eurypedia/estonia/higher-education-funding'),
    ('hr', 'source:hr:eurydice-funding', 'Eurydice (European Commission)', 'Croatia: higher education funding', 'https://eurydice.eacea.ec.europa.eu/eurypedia/croatia/higher-education-funding'),
    ('si', 'source:si:eurydice-funding', 'Eurydice (European Commission)', 'Slovenia: higher education funding', 'https://eurydice.eacea.ec.europa.eu/eurypedia/slovenia/higher-education-funding'),
    ('mt', 'source:mt:eurydice-funding', 'Eurydice (European Commission)', 'Malta: higher education funding', 'https://eurydice.eacea.ec.europa.eu/eurypedia/malta/higher-education-funding'),
    ('lu', 'source:lu:eurydice-funding', 'Eurydice (European Commission)', 'Luxembourg: higher education funding', 'https://eurydice.eacea.ec.europa.eu/eurypedia/luxembourg/higher-education-funding'),
    ('lt', 'source:lt:studyin-fees', 'Education Exchanges Support Foundation (Study in Lithuania)', 'Tuition fees', 'https://studyin.lt/how-to-apply/tuition-fees/'),
    ('au', 'source:au:csp-booklet-2026', 'Australian Government, Department of Education (Study Assist)', '2026 Commonwealth supported places and HECS-HELP information booklet', 'https://www.studyassist.gov.au/download/231/2026-commonwealth-supported-places-and-hecs-help-information-booklet/176/document/pdf'),
    ('jm', 'source:jm:uwi-mona-fees-2026', 'The University of the West Indies, Mona', '2026/2027 undergraduate fee schedule (May 2026)', 'https://www.mona.uwi.edu/sites/default/files/uwi/uwi-mona_2026-2027_undergraduate_fee_schedule_may_2026.pdf'),
    ('bb', 'source:bb:uwi-cavehill-sponsored', 'The University of the West Indies, Cave Hill', 'Information for sponsored students: nationals of Barbados', 'https://www.cavehill.uwi.edu/newstudents/paying-fees/information-for-sponsored-students/'),
    ('us', 'source:us:aamc-tuition-2025', 'Association of American Medical Colleges', 'Tuition and student fees for first-year students, summary statistics 2013-14 through 2026-27 (data as of November 2026)', 'https://www.aamc.org/media/8381/download'),
]
for c, sid, pub, name, url in EU:
    SOURCES.append({'id': sid, 'kind': 'agency_page', 'place': 'place:' + c, 'publisher': pub, 'name': name, 'url': url})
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

PLACE_NAME = {'fr': 'France', 'de': 'Germany', 'nl': 'Netherlands', 'es': 'Spain', 'it': 'Italy', 'pt': 'Portugal', 'ie': 'Ireland',
    'be': 'Belgium (Flanders)', 'at': 'Austria', 'ch': 'Switzerland', 'se': 'Sweden', 'dk': 'Denmark', 'fi': 'Finland', 'pl': 'Poland',
    'cz': 'Czechia', 'sk': 'Slovakia', 'gr': 'Greece', 'cy': 'Cyprus', 'ee': 'Estonia', 'hr': 'Croatia', 'si': 'Slovenia', 'mt': 'Malta',
    'lu': 'Luxembourg', 'lt': 'Lithuania', 'au': 'Australia', 'jm': 'Jamaica', 'bb': 'Barbados', 'us': 'United States'}
FREE_EU = 'Public universities charge home and European (EU, Iceland, Liechtenstein, Norway, Swiss) students no tuition'
def both(c, low, high, cur, year, basis, src, levels=('bachelors', 'graduate')):
    names = {'bachelors': "Bachelor's degree tuition", 'professional': 'Law and pharmacy degree tuition', 'graduate': 'Graduate degree tuition', 'medicine': 'Medical school tuition'}
    return [T(f'tuition:{c}:{lv}', f'place:{c}', lv, low, high, cur, year, basis, src, f'{names[lv]}, {PLACE_NAME[c]}') for lv in levels]

TUITION += (
    both('fr', 178, 178, 'EUR', '2026-27', "Yearly registration fee for a licence at a public university (national rate). Students also pay a yearly student life and campus contribution.", 'source:fr:mesr-droits-2026', ('bachelors',))
    + both('fr', 255, 255, 'EUR', '2026-27', "Yearly registration fee for a master's at a public university (national rate).", 'source:fr:service-public-droits-2026', ('graduate',))
    + both('de', 300, 800, 'EUR', '2026', 'Public universities charge no tuition; students pay a semester contribution of about 150 to 400 euros, twice a year. Baden-Württemberg and Bavaria may charge non-EU students.', 'source:de:daad-costs')
    + both('nl', 2694, 2694, 'EUR', '2026-27', 'Statutory tuition fee (wettelijk collegegeld) for a first bachelor\'s or master\'s.', 'source:nl:rijksoverheid-collegegeld')
    + both('es', 900, 1157, 'EUR', '2024-25', "Public university fees for 60 credits a year: about 15 euros a credit on average, up to 19.29 in Navarra.", 'source:es:precios-publicos-2024', ('bachelors',))
    + both('es', 946, 1802, 'EUR', '2024-25', "Public university master's fees for 60 credits a year: 15.76 euros a credit for masters that lead to a regulated profession, 30.04 for others.", 'source:es:precios-publicos-2024', ('graduate',))
    + both('it', 960, 1550, 'EUR', '2024-25', 'Average yearly student contribution at state universities: about 960 euros across all students, 1,550 among those who pay. Students from lower-income families pay nothing.', 'source:it:mur-contribuzione-2024')
    + both('pt', 495, 697, 'EUR', '2025-26', 'Legal minimum and maximum yearly tuition (propina) for a licenciatura at a public institution.', 'source:pt:dges-propinas', ('bachelors',))
    + both('ie', 2350, 2350, 'EUR', '2026-27', 'Student contribution charge paid by undergraduates whose tuition is covered by the Free Fees Initiative.', 'source:ie:hea-free-fees', ('bachelors',))
    + both('be', 1157, 1157, 'EUR', '2025-26', 'Flemish Community study fee for 60 credits (fixed part plus a per-credit part). The French Community sets its own, lower fee.', 'source:be:vlaanderen-studiegeld')
    + both('at', 0, 0, 'EUR', '2026', 'European Union and European Economic Area students pay no tuition within the standard length of study plus two semesters; after that, 363.36 euros a semester. A small students\' union fee applies.', 'source:at:oesterreich-studienbeitrag')
    + both('ch', 1000, 4000, 'CHF', '2026-27', 'Yearly tuition plus compulsory fees for Swiss students at cantonal universities and the federal institutes: from about 1,000 francs (Geneva) to 4,000 (Università della Svizzera italiana).', 'source:ch:swissuniversities-fees')
    + both('se', 0, 0, 'SEK', '2026', FREE_EU + '.', 'source:se:studyinsweden-fees')
    + both('dk', 0, 0, 'DKK', '2026', FREE_EU + '.', 'source:dk:studyindenmark-fees')
    + both('fi', 0, 0, 'EUR', '2026', FREE_EU + '.', 'source:fi:studyinfinland-fees')
    + both('pl', 0, 0, 'PLN', '2026', 'Full-time study in Polish at public institutions is free for Polish citizens and eligible foreign students.', 'source:pl:study-gov-fees')
    + both('cz', 0, 0, 'CZK', '2026', 'Degree programmes taught in Czech at public institutions are free regardless of nationality.', 'source:cz:studyin-gov')
    + both('sk', 0, 0, 'EUR', '2026', 'Full-time study at public universities is free within the standard length of study.', 'source:sk:minedu-skolne')
    + both('gr', 0, 0, 'EUR', '2026', 'First-cycle study at public universities is free (except the Hellenic Open University and foreign-language programmes).', 'source:gr:eurydice-fees', ('bachelors',))
    + both('cy', 0, 0, 'EUR', '2026', 'The government pays undergraduate fees at public universities for Cypriot and EU students.', 'source:cy:eurydice-funding', ('bachelors',))
    + both('ee', 0, 0, 'EUR', '2026', 'Full-time study in Estonian at public universities is free.', 'source:ee:eurydice-funding')
    + both('hr', 0, 0, 'EUR', '2026', 'Most full-time students at public institutions pay no tuition while they progress on time.', 'source:hr:eurydice-funding')
    + both('si', 0, 0, 'EUR', '2026', 'Full-time state-funded study is free; fees apply to part-time and non-state-funded programmes.', 'source:si:eurydice-funding')
    + both('mt', 0, 0, 'EUR', '2026', 'Full-time undergraduate courses at the University of Malta and the state colleges are free for Maltese and EU students.', 'source:mt:eurydice-funding', ('bachelors',))
    + both('lu', 400, 800, 'EUR', '2026', 'University of Luxembourg enrolment fee: 400 euros a semester in the first year, 200 a semester after.', 'source:lu:eurydice-funding', ('bachelors',))
    + both('lu', 400, 400, 'EUR', '2026', 'University of Luxembourg master\'s enrolment fee for most programmes: 200 euros a semester.', 'source:lu:eurydice-funding', ('graduate',))
    + both('lt', 0, 1300, 'EUR', '2026', 'Free on a state-funded place; paid places start at about 1,300 euros a year.', 'source:lt:studyin-fees', ('bachelors',))
    + both('lt', 0, 2300, 'EUR', '2026', "Free on a state-funded place; paid master's places start at about 2,300 euros a year.", 'source:lt:studyin-fees', ('graduate',))
    + both('au', 4738, 17399, 'AUD', '2026', 'Maximum yearly student contribution for a Commonwealth supported place, by field (most can defer it with a government loan). Full-fee places cost more.', 'source:au:csp-booklet-2026')
    + both('jm', 346533, 587821, 'JMD', '2026-27', 'UWI Mona yearly tuition for most undergraduate programmes: government-sponsored to non-sponsored Jamaican students.', 'source:jm:uwi-mona-fees-2026', ('bachelors',))
    + both('bb', 0, 0, 'BBD', '2026', 'The Government of Barbados pays the economic cost and tuition of a citizen\'s first government-funded undergraduate degree at UWI Cave Hill.', 'source:bb:uwi-cavehill-sponsored', ('bachelors',))
    + both('us', 43016, 68313, 'USD', '2025-26', 'Average first-year tuition, fees and health insurance at US medical schools: public (resident) to private (resident).', 'source:us:aamc-tuition-2025', ('medicine',))
)

# Where one national fee (or no fee) covers every public degree, the same figure applies to medicine, law and pharmacy.
SOURCES += [
    {'id': 'source:ca:statcan-37-10-0003', 'kind': 'dataset', 'place': 'place:ca', 'publisher': 'Statistics Canada',
     'name': 'Table 37-10-0003-01: Canadian undergraduate tuition fees by field of study (current dollars), 2026/2027',
     'url': 'https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3710000301', 'type': 'source', 'tier': 'primary', 'retrieved': CHECKED},
    {'id': 'source:us:aacp-tuition-2025', 'kind': 'dataset', 'place': 'place:us', 'publisher': 'American Association of Colleges of Pharmacy',
     'name': '2025-26 Tuition and Fees at U.S. Colleges and Schools of Pharmacy (average yearly Pharm.D. tuition: public resident, public nonresident, private)',
     'url': 'https://public.tableau.com/app/profile/aacpdata/viz/2025-26TuitionandFeesatU_S_CollegesandSchoolsofPharmacy/TuitionandFeesDashboard', 'type': 'source', 'tier': 'primary', 'retrieved': CHECKED},
    {'id': 'source:us:accesslex-aba-tuition-2025', 'kind': 'dataset', 'place': 'place:us', 'publisher': 'AccessLex Institute (American Bar Association required disclosures)',
     'name': 'Thinking about law school: average annual full-time tuition, 2025 academic year (public resident, public nonresident, private)',
     'url': 'https://www.accesslex.org/sites/default/files/2026-09/AccessLex_ThinkingAboutLawSchool_Infographic_092526.pdf', 'type': 'source', 'tier': 'secondary', 'retrieved': CHECKED},
]
TUITION += [
    T('tuition:ca:medicine', 'place:ca', 'medicine', 16972, 16972, 'CAD', '2026-27',
      'Average yearly tuition for Canadian students in undergraduate medicine.', 'source:ca:statcan-37-10-0003', 'Medical school tuition, Canada'),
    T('tuition:ca:professional', 'place:ca', 'professional', 14254, 15736, 'CAD', '2026-27',
      'Average yearly tuition for Canadian students: pharmacy (about $14,300) and law (about $15,700).', 'source:ca:statcan-37-10-0003', 'Law and pharmacy degree tuition, Canada'),
    dict(T('tuition:us:professional', 'place:us', 'professional', 25477, 59565, 'USD', '2025-26',
      'Average yearly tuition: Pharm.D. programmes run from about $25,500 (public, in-state) to $47,900 (private); law schools from about $32,000 (public, resident) to $59,600 (private).',
      'source:us:aacp-tuition-2025', 'Law and pharmacy degree tuition, United States'),
      sources=[{'source': 'source:us:aacp-tuition-2025'}, {'source': 'source:us:accesslex-aba-tuition-2025'}]),
] + [dict(t, id=f'tuition:au:{lv}', level=lv, name=f'{nm}, Australia',
          basis=t['basis'] + ' The fields include medicine, law and pharmacy: law sits in the top band.')
     for t in TUITION if t['id'] == 'tuition:au:bachelors'
     for lv, nm in (('medicine', 'Medical school tuition'), ('professional', 'Law and pharmacy degree tuition'))]

def _src(id_, place, pub, name, url, tier='primary', kind='agency_page'):
    return {'id': id_, 'kind': kind, 'place': place, 'publisher': pub, 'name': name, 'url': url, 'type': 'source', 'tier': tier, 'retrieved': CHECKED}
SOURCES += [
    _src('source:gt:usac-csu-acta-16-2025', 'place:gt', 'Universidad de San Carlos de Guatemala, Consejo Superior Universitario',
         'Acta 16-2025: exoneración del pago de matrícula estudiantil, ciclo 2026 (normal fee Q101 first year, Q91 after)', 'https://secgen.usac.edu.gt/actascsu/archivos/ACTA_No_16-2025.pdf'),
    _src('source:cr:ucr-aranceles-2026', 'place:cr', 'Universidad de Costa Rica, Oficina de Administración Financiera', 'Aranceles 2026 (cost per credit and 12-credit cap per term)', 'https://oaf.ucr.ac.cr/aranceles'),
    _src('source:cr:ucr-rectoria-costo-2026', 'place:cr', 'Universidad de Costa Rica, Rectoría', 'Costo anual de la matrícula 2026 para carreras de alta demanda', 'https://rectoria.ucr.ac.cr/index.php/node/244'),
    _src('source:bs:ub-tuition-fees', 'place:bs', 'University of The Bahamas', 'Tuition and fees (Bahamian rate per contact hour)', 'https://www.ub.edu.bs/admissions/tuition-fees/'),
    _src('source:do:uasd-categorias', 'place:do', 'Universidad Autónoma de Santo Domingo', 'Programa de categorías: tarifas por categoría y por crédito (resoluciones 2012-178 y 2012-354)', 'https://uasd.edu.do/bienestar-estudiantil/programa-de-categorias/'),
    _src('source:lv:eurydice-funding', 'place:lv', 'Eurydice (European Commission)', 'Latvia: higher education funding', 'https://eurydice.eacea.ec.europa.eu/eurypedia/latvia/higher-education-funding'),
]
PLACE_NAME.update({'gb': 'England', 'gt': 'Guatemala', 'cr': 'Costa Rica', 'bs': 'The Bahamas', 'do': 'Dominican Republic', 'lv': 'Latvia'})
ALL4 = ('bachelors', 'medicine', 'professional')
TUITION += (
    both('gt', 0, 91, 'GTQ', '2026', 'Universidad de San Carlos, the public university, charges Guatemalan undergraduates only a yearly enrolment fee of 91 quetzales (101 in the first year), waived for 2026. Medicine and law are undergraduate degrees there.', 'source:gt:usac-csu-acta-16-2025', ALL4)
    + both('cr', 0, 385200, 'CRC', '2026', 'Universidad de Costa Rica: 16,050 colones a credit, capped at 12 credits (192,600) a term, so up to about 385,200 a year; means-tested grants cut this by 45 to 100 percent.', 'source:cr:ucr-aranceles-2026', ('bachelors',))
    + both('cr', 0, 402375, 'CRC', '2026', 'Universidad de Costa Rica: about 402,375 colones a year for high-demand degrees, with student services included; means-tested grants cut this by 45 to 100 percent.', 'source:cr:ucr-rectoria-costo-2026', ('medicine', 'professional'))
    + both('cr', 0, 585240, 'CRC', '2026', 'Universidad de Costa Rica graduate fee: 24,385 colones a credit, capped at 12 credits a term; means-tested grants cut this by 45 to 100 percent.', 'source:cr:ucr-aranceles-2026', ('graduate',))
    + both('bs', 3450, 5175, 'BSD', '2026', 'University of The Bahamas Bahamian rate: 115 dollars a contact hour for lower-level courses and 172.50 for upper-level, at about 30 hours a year. Course fees are extra.', 'source:bs:ub-tuition-fees', ALL4)
    + both('do', 0, 9000, 'DOP', '2023', 'Universidad Autónoma de Santo Domingo, by category: graduates of public high schools pay no credit fee; the top category pays 3,000 pesos a term plus 75 a credit, about 9,000 a year.', 'source:do:uasd-categorias', ALL4)
    + both('lv', 0, 6782, 'USD', '2023', 'Free on a state-funded place; the average fee for a paid bachelor\'s place at a public institution is about 6,782 US dollars a year. Medicine and dentistry cost the most.', 'source:lv:eurydice-funding', ('bachelors',))
)

SOURCES += [
    _src('source:ro:unibuc-taxe-licenta-2026', 'place:ro', 'Universitatea din București', 'Taxele de școlarizare, studii universitare de licență, anul universitar 2026-2027', 'https://unibuc.ro/wp-content/uploads/2026/03/Taxe-de-scolarizare-Studii-licenta-2026-2027.pdf', kind='fee_schedule'),
    _src('source:ro:umfcd-oferta-2026', 'place:ro', 'Universitatea de Medicină și Farmacie „Carol Davila” din București', 'Oferta anuală de școlarizare, programe de licență, 2026-2027 (taxa anuală de studii)', 'https://umfcd.ro/wp-content/uploads/2026/ADMITERE_2026/OFERTA_ANUALA_DE_SCOLARIZARE/Oferta%20anuala%20de%20scolarizare%20programe%20de%20licenta.pdf', kind='fee_schedule'),
    _src('source:ro:eurydice-funding', 'place:ro', 'Eurydice (European Commission)', 'Romania: higher education funding', 'https://eurydice.eacea.ec.europa.eu/eurypedia/romania/higher-education-funding'),
    _src('source:bg:ms-decision-438-2026', 'place:bg', 'Министерски съвет (Council of Ministers), published by the Ministry of Education and Science', 'Решение № 438 от 3 юни 2026 г. за утвърждаване на таксите за обучение в държавните висши училища за учебната 2026/2027 година', 'https://www.mon.bg/nfs/2026/06/26rh438-taksi-dvu_11062026.pdf', kind='regulation'),
    _src('source:hu:elte-onkoltseg', 'place:hu', 'Eötvös Loránd Tudományegyetem', 'Költségtérítés / önköltség összege (2026/2027)', 'https://barczi.elte.hu/koltsegterites-onkoltseg-osszege', kind='fee_schedule'),
    _src('source:hu:semmelweis-aok-felveteli', 'place:hu', 'Semmelweis Egyetem, Általános Orvostudományi Kar', 'Felvételi tájékoztató: általános orvos szak, önköltség összege', 'https://semmelweis.hu/aok/felveteli/felveteli-tajekoztato/'),
    _src('source:mx:unam-enes-cuota', 'place:mx', 'Universidad Nacional Autónoma de México (ENES León)', '¿Cuál es el monto de la colegiatura e inscripción? La UNAM no cobra colegiatura; cuota reglamentaria anual de 20 centavos', 'https://enes.unam.mx/aspirantes.html'),
    _src('source:bb:cavehill-ug-fees-2025', 'place:bb', 'The University of the West Indies, Cave Hill', 'Undergraduate financial information 2025/2026 (fee booklet)', 'https://www.cavehill.uwi.edu/studentfinancing/wp-content/uploads/sites/95/Resources/Fees/CH_UG_FeeBooklet_2025-26.pdf', kind='fee_schedule'),
]
PLACE_NAME.update({'ro': 'Romania', 'bg': 'Bulgaria', 'hu': 'Hungary', 'mx': 'Mexico', 'ag': 'Antigua and Barbuda', 'dm': 'Dominica', 'gd': 'Grenada',
                   'kn': 'St Kitts and Nevis', 'lc': 'Saint Lucia', 'vc': 'St Vincent and the Grenadines', 'bz': 'Belize'})
FREE_STATE = 'Free on a state-funded place. '
TUITION += (
    both('ro', 0, 8800, 'RON', '2026-27', FREE_STATE + "On a paid place, the University of Bucharest charges 5,500 to 8,800 lei a year for a first-year bachelor's (law is the highest).", 'source:ro:unibuc-taxe-licenta-2026', ('bachelors',))
    + both('ro', 0, 19000, 'RON', '2026-27', FREE_STATE + 'On a paid place, Carol Davila University in Bucharest charges 19,000 lei a year for medicine.', 'source:ro:umfcd-oferta-2026', ('medicine',))
    + [dict(t, sources=[{'source': 'source:ro:unibuc-taxe-licenta-2026'}, {'source': 'source:ro:umfcd-oferta-2026'}]) for t in
       both('ro', 0, 10000, 'RON', '2026-27', FREE_STATE + 'On a paid place: law 8,800 lei a year at the University of Bucharest, pharmacy 10,000 at Carol Davila.', 'source:ro:unibuc-taxe-licenta-2026', ('professional',))]
    + both('bg', 270, 570, 'EUR', '2026-27', 'Every student at a state university pays a yearly fee set by the Council of Ministers; for state-funded bachelor\'s places it runs from about 270 euros (Sofia University) to 570.', 'source:bg:ms-decision-438-2026', ('bachelors',))
    + both('bg', 510, 770, 'EUR', '2026-27', "Council of Ministers yearly fee for a state-funded master's after a bachelor's, for example 510 to 770 euros at Sofia University.", 'source:bg:ms-decision-438-2026', ('graduate',))
    + both('bg', 480, 800, 'EUR', '2026-27', 'Council of Ministers yearly fee for state-funded places in medicine: 480 euros at Sofia University to 800 in the first year in Varna.', 'source:bg:ms-decision-438-2026', ('medicine',))
    + both('bg', 410, 600, 'EUR', '2026-27', 'Council of Ministers yearly fee for state-funded places in law (about 410 to 560 euros) and pharmacy (480 to 600).', 'source:bg:ms-decision-438-2026', ('professional',))
    + both('hu', 0, 590000, 'HUF', '2026-27', 'Free with a state scholarship. Self-funded bachelor\'s students at Eötvös Loránd University pay 295,000 forints a semester (2026 entrants).', 'source:hu:elte-onkoltseg', ('bachelors',))
    + both('hu', 0, 830000, 'HUF', '2026-27', "Free with a state scholarship. Self-funded master's students at Eötvös Loránd University pay 415,000 forints a semester (2026 entrants).", 'source:hu:elte-onkoltseg', ('graduate',))
    + both('hu', 0, 3900000, 'HUF', '2026-27', 'Free with a state scholarship. Self-funded medical students at Semmelweis University pay 1,950,000 forints a semester.', 'source:hu:semmelweis-aok-felveteli', ('medicine',))
    + both('mx', 0, 0, 'MXN', '2026', 'The national university (UNAM) charges no tuition: a yearly fee of 20 centavos, plus any voluntary contribution. State universities set their own fees.', 'source:mx:unam-enes-cuota', ('bachelors', 'medicine', 'professional'))
)
for c in ('dm', 'gd', 'kn', 'lc', 'vc', 'bz'):
    TUITION += both(c, 6300, 16633, 'BBD', '2025-26', 'University of the West Indies, Cave Hill, for students from contributing countries without a campus: tuition of 6,300 Barbados dollars a year, plus up to about 10,300 of discounted economic cost unless your government pays it.', 'source:bb:cavehill-ug-fees-2025', ('bachelors',))

FLAT = ['fr', 'de', 'nl', 'at', 'ch', 'se', 'dk', 'fi', 'pl', 'cz', 'sk', 'ee', 'hr', 'si', 'be', 'it', 'gb', 'ie', 'pt', 'gr', 'mt']
for t in [t for t in TUITION if t['level'] == 'bachelors' and t['place'].split(':')[1] in FLAT]:
    c = t['place'].split(':')[1]
    for lv, nm in (('medicine', 'Medical school tuition'), ('professional', 'Law and pharmacy degree tuition')):
        if any(u['id'] == f'tuition:{c}:{lv}' for u in TUITION):
            continue
        x = dict(t, id=f'tuition:{c}:{lv}', level=lv, name=f'{nm}, {PLACE_NAME[c]}',
                 basis=t['basis'] + ' The same fee applies to medicine, law and pharmacy degrees at public universities.')
        TUITION.append(x)

# Degree steps whose level the wording alone doesn't settle.
OVERRIDE = {
    'requirement:world:medical-degree': ['medicine'],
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
