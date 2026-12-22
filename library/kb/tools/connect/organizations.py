"""Organizations added for IPN Connect: ones that supply the experience routes need, read from their own
pages, with `offers` (project types) and `serves` (places beyond their own they take people from).

Writes records/<place>/opportunity-organizations.json for each place, then sets offers and serves on
existing organizations listed in TAG and UPDATE. Running it again gives the same files.
"""
import os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(__file__))
from common import KB, records, dump
import glob, json

TODAY = '2026-12-17'
R = records()
roles = {r['id'] for r in R.values() if r['type'] == 'role'}
P = lambda *s: ['projecttype:world:' + x for x in s]
W, EU = ['place:world'], ['place:eu']

# ---- United States. Tuple: slug, name, kind, url, what it does, related roles, offers, careers page,
# psychedelic, notes, (source slug, source name, source url)
US_ORGS = [
 # id slug, name, kind, url, role, relatedTo roles, offers, careers, psychedelic, notes, source (id slug, name, url)
 ('pep', 'Psychedelic Education Partnership and its University Psychedelic Education Program (U-PEP)', 'network',
  'https://psychedeliceducationpartnership.org/',
  'A nonprofit that trains university faculty to teach psychedelic science in health programs; its faculty fellows are the pool IPN Connect hopes to draw live projects from.',
  ['mental-health-counselor', 'clinical-social-worker', 'psychiatric-nurse-practitioner', 'psychologist', 'psychedelic-studies-professor', 'curriculum-developer'],
  P('teaching-project', 'research-team-project', 'clinical-practicum-site'), None, True,
  'Runs U-PEP for the future workforce and C-PEP for current clinicians. Fellows come from nursing, social work, medicine, counseling and psychology programs. IPN is approaching them about posting projects (Dec 2026).',
  ('pep-home', 'Psychedelic Education Partnership: home page', 'https://psychedeliceducationpartnership.org/')),
 ('ssdp', 'Students for Sensible Drug Policy (SSDP)', 'advocacy', 'https://ssdp.org/',
  'A youth-led network of campus chapters that change campus and public drug policy and run peer drug education.',
  ['student-organizer', 'community-organizer', 'policy-advocate', 'volunteer-coordinator', 'equity-advocate'],
  ['organizing-campaign', 'policy-research-brief', 'peer-support-volunteer'], None, True,
  'Chapters are how most students get organizing experience; it also holds regular online trainings.',
  ('ssdp-home', 'Students for Sensible Drug Policy: home page', 'https://ssdp.org/')),
 ('dpa', 'Drug Policy Alliance', 'advocacy', 'https://drugpolicy.org/',
  'A national nonprofit working on drug policy reform through policy, organizing and public education.',
  ['policy-advocate', 'policy-analyst', 'lobbyist', 'drug-policy-attorney', 'community-organizer', 'drug-policy-researcher'],
  ['policy-research-brief', 'organizing-campaign'], 'https://drugpolicy.org/careers/', True,
  'Covers psychedelics within broader drug policy; a source of policy jobs and internships for the posted feed.',
  ('dpa-home', 'Drug Policy Alliance: home page', 'https://drugpolicy.org/')),
 ('pmc', 'Psychedelic Medicine Coalition', 'advocacy', 'https://psychedelicmedicinecoalition.org/',
  'A nonpartisan Washington, D.C. nonprofit working with businesses, clinicians and lawmakers to bring approved psychedelic medicines into mainstream care.',
  ['policy-advocate', 'lobbyist', 'legislative-staffer', 'policy-analyst', 'government-regulator'],
  ['policy-research-brief'], None, True, '',
  ('pmc-home', 'Psychedelic Medicine Coalition: home page', 'https://psychedelicmedicinecoalition.org/')),
 ('pba', 'Psychedelic Bar Association', 'professional_association', 'https://thepsychedelicbar.org/',
  'An association of attorneys working on psychedelic law, with committees on regulation, religious use, intellectual property, ethics and business; open to law students and paralegals.',
  ['drug-policy-attorney', 'psychedelic-business-attorney', 'religious-freedom-attorney', 'regulatory-attorney', 'paralegal'],
  ['policy-research-brief'], None, True,
  'Offers continuing legal education, networking and committee publications.',
  ('pba-about', 'Psychedelic Bar Association: the what, who, why and how', 'https://thepsychedelicbar.org/the-what-who-why-and-how-of-the-psychedelic-bar-association/')),
 ('fireside', 'Fireside Project psychedelic support line', 'network', 'https://firesideproject.org/',
  'A free, confidential psychedelic support line answered by trained peer volunteers.',
  ['peer-support-line-volunteer', 'integration-coach', 'psychedelic-sitter', 'peer-support-specialist'],
  ['peer-support-volunteer'], None, True,
  'More than 100 volunteers and about 43,000 conversations so far.',
  ('fireside-home', 'Fireside Project: home page', 'https://firesideproject.org/')),
 ('zendo', 'Zendo Project', 'training_program', 'https://zendoproject.org/',
  'Trains peers in psychedelic support and sends trained volunteers to festivals and events to run care spaces.',
  ['event-harm-reduction-worker', 'psychedelic-sitter', 'peer-support-line-volunteer'],
  ['peer-support-volunteer'], None, True,
  'Volunteers are trained before each event; an 8-hour course offers continuing education credits for clinicians.',
  ('zendo-home', 'Zendo Project: home page', 'https://zendoproject.org/')),
 ('cpph', 'Center for Psychedelic Public Health (CPPH)', 'research_center', 'https://www.psychedelicpublichealth.org/',
  'A Berkeley-based center building psychedelic public health as a field through research and evaluation, field development, technical assistance and knowledge sharing.',
  ['public-health-researcher', 'health-education-specialist', 'policy-analyst', 'equity-advocate', 'drug-policy-researcher'],
  ['research-fellowship-placement', 'policy-research-brief', 'published-work'], 'https://www.psychedelicpublichealth.org/fellowship', True,
  'Runs the CPPH Fellowship: fellows work on field strategy, applied projects in policy and community care, newsletters and webinars, and represent CPPH at conferences and in publications. Its page does not say who is eligible, how long it lasts or whether it is paid; ask CPPH. Also the outside evaluator of Zendo Project trainings. Raised at the Zendo x IPN meeting, Dec 22 2026.',
  ('cpph-home', 'Center for Psychedelic Public Health: home page', 'https://www.psychedelicpublichealth.org/')),
 ('dancesafe', 'DanceSafe', 'network', 'https://dancesafe.org/',
  'A peer harm reduction nonprofit in music and nightlife: free on-site drug checking, education and test kits.',
  ['drug-checking-technician', 'event-harm-reduction-worker', 'outreach-worker'],
  ['peer-support-volunteer'], None, True, '',
  ('dancesafe-home', 'DanceSafe: home page', 'https://dancesafe.org/')),
 ('nhrc', 'National Harm Reduction Coalition', 'network', 'https://www.harmreduction.org/',
  'Builds harm reduction programs with and for people who use drugs through training, technical help, grants and advocacy.',
  ['outreach-worker', 'syringe-services-worker', 'community-organizer', 'recovery-coach'],
  ['peer-support-volunteer', 'organizing-campaign'], None, False,
  'Not psychedelic-specific; listed because it is the national starting point for harm reduction work.',
  ('nhrc-home', 'National Harm Reduction Coalition: home page', 'https://www.harmreduction.org/')),
 ('reason-for-hope', 'Reason for Hope', 'advocacy', 'https://reasonforhope.org/',
  'A nonprofit advocating for access to psychedelic therapies to prevent deaths of despair.',
  ['policy-advocate', 'community-organizer'], ['organizing-campaign', 'policy-research-brief'], None, True, '',
  ('rfh-home', 'Reason for Hope: home page', 'https://reasonforhope.org/')),
 ('chacruna', 'Chacruna Institute for Psychedelic Plant Medicines', 'network', 'https://chacruna.net/',
  'Publishes research and essays on psychedelic plant medicines, runs courses and funds Indigenous-led projects through its Indigenous Reciprocity Initiative; offers internships, mentorships and a volunteer program.',
  ['ethnobotanist', 'equity-advocate', 'religious-freedom-attorney', 'writer-author', 'journalist', 'translator-interpreter', 'psychedelic-social-scientist'],
  ['benefit-sharing-research', 'published-work', 'translation-project'], None, True,
  'Chacruna Latinoamérica publishes in Spanish.',
  ('chacruna-home', 'Chacruna: home page', 'https://chacruna.net/')),
 ('maps', 'Multidisciplinary Association for Psychedelic Studies (MAPS)', 'research', 'https://maps.org/',
  'A nonprofit, founded in 1986, working on legal, evidence-based pathways to psychedelics through research, education and policy.',
  ['psychedelic-researcher', 'policy-advocate', 'science-communicator', 'fundraiser'],
  ['policy-research-brief', 'published-work'], None, True, '',
  ('maps-home', 'MAPS: home page', 'https://maps.org/')),
 ('lucid-news', 'Lucid News', 'company', 'https://www.lucid.news/',
  'A news outlet covering psychedelic science, policy and business.',
  ['journalist', 'editor', 'science-communicator', 'writer-author'], ['published-work'], None, True, '',
  ('lucid-home', 'Lucid News: home page', 'https://www.lucid.news/')),
 ('psychedelics-today', 'Psychedelics Today', 'company', 'https://psychedelicstoday.com/',
  'A media and education company: articles, a podcast and an online education center on psychedelics.',
  ['podcast-video-producer', 'writer-author', 'science-communicator', 'curriculum-developer'],
  ['published-work', 'teaching-project'], None, True, '',
  ('ptoday-home', 'Psychedelics Today: home page', 'https://psychedelicstoday.com/')),
 ('fluence', 'Fluence', 'training_program', 'https://www.fluencetraining.com/',
  'Trains clinicians, students and research staff in psychedelic care, and trains trial teams for drug developers.',
  ['psychedelic-assisted-therapist', 'ketamine-assisted-clinician', 'trial-session-therapist', 'clinical-research-coordinator'],
  ['legal-setting-placement', 'own-practice-supervision'], None, True, '',
  ('fluence-home', 'Fluence: home page', 'https://www.fluencetraining.com/')),
 ('csp', 'Council on Spiritual Practices', 'network', 'https://csp.org/',
  'A collaboration of spiritual guides, scientists and religion scholars; publishes a code of ethics for spiritual guides and work on religious freedom.',
  ['spiritual-director', 'ceremony-facilitator', 'religious-freedom-attorney', 'chaplain'],
  ['own-practice-supervision'], None, True, '',
  ('csp-home', 'Council on Spiritual Practices: home page', 'https://csp.org/')),
 ('seb', 'Society for Ethnobotany', 'professional_association', 'https://www.econbot.org/',
  'A professional society for the study of how people use plants; publishes the journal Ethnobotany and Economic Botany and runs student events.',
  ['ethnobotanist', 'natural-products-chemist'], ['benefit-sharing-research'], None, False,
  'Formerly the Society for Economic Botany.',
  ('seb-home', 'Society for Ethnobotany: home page', 'https://www.econbot.org/')),
 ('nama', 'North American Mycological Association', 'network', 'https://namyco.org/',
  'A nonprofit of professional and amateur mycologists with over 90 affiliated mushroom clubs in the United States, Canada and Mexico.',
  ['mycologist-cultivator'], ['cultivation-skills'], None, False,
  'Local clubs teach identification and cultivation; not psychedelic-specific.',
  ('nama-home', 'North American Mycological Association: home page', 'https://namyco.org/')),
 ('definium', 'Definium Therapeutics (formerly MindMed)', 'company', 'https://mindmed.co/careers/',
  'A drug developer running trials of psychedelic medicines for psychiatric conditions; works remote-first.',
  ['clinical-research-associate', 'regulatory-affairs-specialist', 'pharmacovigilance-specialist', 'drug-development-scientist', 'clinical-pharmacologist'],
  ['regulatory-quality-project'], 'https://mindmed.co/careers/', True,
  'Its careers page is one source for the posted jobs feed.',
  ('definium-careers', 'Definium Therapeutics: careers', 'https://mindmed.co/careers/')),
]


# Organizations in US_ORGS that take people from other countries.
US_SERVES = {'chacruna': W, 'maps': W, 'zendo': W, 'psychedelics-today': W}

# ---- Outside the United States. Tuple: place, slug, name, kind, url, what it does, related roles, offers,
# serves, psychedelic, notes, source url, source name
WORLD_ORGS = [
 ('gb', 'idpc', 'International Drug Policy Consortium (IDPC)', 'advocacy', 'https://idpc.net/',
  'A global network of organizations advocating for drug policies that advance social justice and human rights, including at the United Nations.',
  ['international-drug-policy-specialist', 'policy-analyst', 'policy-advocate', 'drug-policy-researcher'],
  P('policy-research-brief', 'organizing-campaign'), W, False, 'Its members are organizations in many countries; a way in for policy work anywhere.',
  'https://idpc.net/', 'International Drug Policy Consortium: home page'),
 ('gb', 'hri', 'Harm Reduction International', 'advocacy', 'https://hri.global/',
  'Publishes the Global State of Harm Reduction and research on drug policy and human rights, and runs the international harm reduction conference.',
  ['international-drug-policy-specialist', 'harm-reduction-program-manager', 'drug-policy-researcher', 'policy-analyst'],
  P('policy-research-brief'), W, False, '', 'https://hri.global/', 'Harm Reduction International: home page'),
 ('gb', 'talkingdrugs', 'TalkingDrugs', 'company', 'https://www.talkingdrugs.org/',
  'An online publication of drug policy and harm reduction stories from around the world, written by people in the field.',
  ['journalist', 'writer-author', 'editor', 'science-communicator'],
  P('published-work'), W, False, '', 'https://www.talkingdrugs.org/', 'TalkingDrugs: home page'),
 ('eu', 'parea', 'Psychedelic Access and Research European Alliance (PAREA)', 'advocacy', 'https://parea.eu/',
  'Works to bring psychedelic-assisted care into European health systems, accessible and reimbursed, through European Union advocacy.',
  ['policy-advocate', 'policy-analyst', 'lobbyist', 'international-drug-policy-specialist'],
  P('policy-research-brief'), EU, True, '', 'https://parea.eu/', 'PAREA: home page'),
 ('nl', 'open-foundation', 'OPEN Foundation', 'training_program', 'https://open-foundation.org/',
  'Europe\'s longest-running nonprofit for psychedelic science and therapy (since 2007); OPEN Academy trains mental health practitioners in psychedelic therapy.',
  ['psychedelic-assisted-therapist', 'psychologist', 'psychiatrist', 'facilitator-trainer', 'psychedelic-researcher'],
  P('own-practice-supervision'), EU, True, '', 'https://open-foundation.org/', 'OPEN Foundation: home page'),
 ('gb', 'breaking-convention', 'Breaking Convention', 'network', 'https://www.breakingconvention.co.uk/',
  'Europe\'s largest conference on psychedelic research: a multidisciplinary meeting with more than 200 presenters, held at UK universities.',
  ['event-producer', 'psychedelic-researcher', 'psychedelic-social-scientist', 'science-communicator'],
  P('organizing-campaign'), [], True, '', 'https://www.breakingconvention.co.uk/', 'Breaking Convention: home page'),
 ('gb', 'drug-science', 'Drug Science', 'research', 'https://www.drugscience.org.uk/',
  'An independent scientific body publishing evidence on drugs, including psychedelics, for the public, media and policy makers.',
  ['drug-policy-researcher', 'science-communicator', 'policy-analyst', 'psychedelic-researcher'],
  P('policy-research-brief', 'published-work'), [], True, '', 'https://www.drugscience.org.uk/', 'Drug Science: home page'),
 ('gb', 'beckley-foundation', 'Beckley Foundation', 'research', 'https://www.beckleyfoundation.org/',
  'A UK nonprofit (Oxford) behind key studies of the psychedelic renaissance, with neuroimaging research and drug policy work.',
  ['psychedelic-researcher', 'psychedelic-neuroscientist', 'drug-policy-researcher'],
  P('research-team-project', 'policy-research-brief'), [], True, '', 'https://www.beckleyfoundation.org/', 'Beckley Foundation: home page'),
 ('gb', 'compass-pathways', 'Compass Pathways', 'company', 'https://compasspathways.com/',
  'A company developing psilocybin treatment for mental health conditions through clinical trials.',
  ['drug-development-scientist', 'regulatory-affairs-specialist', 'clinical-research-associate', 'medical-science-liaison', 'pharmacovigilance-specialist'],
  P('regulatory-quality-project', 'research-team-project'), [], True, 'Also hires in the United States; its US roles appear in the posted jobs feed.',
  'https://compasspathways.com/', 'Compass Pathways: home page'),
 ('gb', 'the-loop', 'The Loop', 'network', 'https://wearetheloop.org/',
  'The UK\'s first dedicated drug checking charity, testing at events and in city services.',
  ['drug-checking-technician', 'event-harm-reduction-worker', 'harm-reduction-educator'],
  P('peer-support-volunteer'), [], False, '', 'https://wearetheloop.org/', 'The Loop: home page'),
 ('gb', 'release', 'Release', 'advocacy', 'https://www.release.org.uk/',
  'A UK charity giving legal advice to people who use drugs and doing research and campaigning on drug laws.',
  ['drug-policy-attorney', 'criminal-defense-attorney', 'policy-analyst', 'paralegal'],
  P('policy-research-brief'), [], False, '', 'https://www.release.org.uk/', 'Release: home page'),
 ('gb', 'psychedelic-society', 'The Psychedelic Society', 'network', 'https://psychedelicsociety.org.uk/',
  'A UK community offering psychedelic education, integration circles and events.',
  ['integration-coach', 'community-organizer', 'event-producer'],
  P('organizing-campaign'), [], True, '', 'https://psychedelicsociety.org.uk/', 'The Psychedelic Society: home page'),
 ('pt', 'kosmicare', 'Kosmicare', 'network', 'https://www.kosmicare.org/',
  'A Portuguese harm reduction organization offering drug checking, psychological support and drug policy work.',
  ['drug-checking-technician', 'event-harm-reduction-worker', 'psychedelic-sitter', 'psychologist'],
  P('peer-support-volunteer'), [], True, 'Site in Portuguese.', 'https://www.kosmicare.org/', 'Kosmicare: home page'),
 ('es', 'energy-control', 'Energy Control', 'network', 'https://energycontrol-international.org/',
  'A Spanish harm reduction project whose lab runs an international mail-in drug checking service.',
  ['drug-checking-technician', 'analytical-chemist', 'harm-reduction-educator'],
  P('peer-support-volunteer'), [], False, '', 'https://energycontrol-international.org/', 'Energy Control International: home page'),
 ('ca', 'therapsil', 'TheraPsil', 'training_program', 'https://therapsil.ca/',
  'A Canadian nonprofit that trains clinicians in psilocybin and MDMA-assisted therapy, helps patients apply for legal access and works with volunteers and committees worldwide.',
  ['psychedelic-assisted-therapist', 'patient-advocate', 'policy-advocate', 'facilitator-trainer'],
  P('legal-setting-placement', 'organizing-campaign', 'own-practice-supervision'), W, True,
  'Canada allows psilocybin therapy case by case through Special Access and section 56 exemptions.',
  'https://therapsil.ca/', 'TheraPsil: home page'),
 ('ca', 'cssdp', 'Canadian Students for Sensible Drug Policy (CSSDP)', 'advocacy', 'https://cssdp.org/',
  'A grassroots youth and student network with chapters across Canada working on drug policy as a health issue.',
  ['student-organizer', 'community-organizer', 'policy-advocate'],
  P('organizing-campaign', 'policy-research-brief'), [], False, '', 'https://cssdp.org/', 'CSSDP: home page'),
 ('ca', 'cdpc', 'Canadian Drug Policy Coalition', 'advocacy', 'https://www.drugpolicy.ca/',
  'A coalition of more than 100 organizations and 7,000 people advocating for drug policy grounded in human rights and public health.',
  ['policy-advocate', 'policy-analyst', 'drug-policy-researcher'],
  P('policy-research-brief'), [], False, '', 'https://www.drugpolicy.ca/', 'Canadian Drug Policy Coalition: home page'),
 ('ca', 'psycan', 'PsyCan (Psychedelic Medicine and Therapy trade association)', 'network', 'https://www.psychedelicscanada.org/',
  'The not-for-profit trade association for legally operating Canadian psychedelic medicine and therapy companies.',
  ['regulatory-affairs-specialist', 'compliance-officer', 'business-development', 'founder-executive'],
  P('regulatory-quality-project', 'legal-setting-placement'), [], True, '', 'https://www.psychedelicscanada.org/', 'PsyCan: home page'),
 ('jm', 'mycomeditations', 'MycoMeditations', 'company', 'https://www.mycomeditations.com/',
  'Runs psilocybin mushroom retreats in Jamaica, where they are legal, with licensed mental health professionals.',
  ['retreat-facilitator', 'retreat-center-operator', 'psychedelic-assisted-therapist', 'integration-coach'],
  P('legal-setting-placement'), [], True, 'A business; it hires rather than places trainees.', 'https://www.mycomeditations.com/', 'MycoMeditations: home page'),
 ('cz', 'czeps', 'Czech Psychedelic Society (CZEPS)', 'network', 'https://czeps.org/',
  'Shares information on the benefits and risks of psychedelics, works to bring them into therapy and to reduce risks, and connects experts with the public.',
  ['community-organizer', 'science-communicator', 'harm-reduction-educator', 'psychedelic-researcher'],
  P('organizing-campaign', 'published-work'), [], True, 'Site in Czech.', 'https://czeps.org/', 'CZEPS: home page'),
 ('ch', 'saept', 'Swiss Society for Psychedelic-Assisted Therapy (Schweizerische Gesellschaft für Psychedelika-assistierte Therapie)', 'professional_association', 'https://www.saept.ch/',
  'A professional society since 1986 that trains doctors and therapists in psychedelic-assisted therapy and supports those holding Swiss exemption permits to use it.',
  ['psychedelic-assisted-therapist', 'psychiatrist', 'psychologist', 'facilitator-trainer'],
  P('legal-setting-placement', 'own-practice-supervision'), [], True, 'Site in German.', 'https://www.saept.ch/', 'Swiss Society for Psychedelic-Assisted Therapy: home page'),
 ('be', 'modus-vivendi', 'Modus Vivendi', 'network', 'https://www.modusvivendi-be.org/',
  'A Belgian harm reduction organization running party-scene services and drug checking.',
  ['harm-reduction-educator', 'event-harm-reduction-worker', 'drug-checking-technician'],
  P('peer-support-volunteer'), [], False, 'Site in French.', 'https://www.modusvivendi-be.org/', 'Modus Vivendi: home page'),
 ('fr', 'techno-plus', 'Techno+', 'network', 'https://technoplus.org/',
  'A French harm reduction association run by volunteer teams at techno parties since 1995, with consultations on psychedelic use.',
  ['event-harm-reduction-worker', 'harm-reduction-educator', 'psychedelic-sitter'],
  P('peer-support-volunteer'), [], False, 'Site in French.', 'https://technoplus.org/', 'Techno+: home page'),
 ('au', 'prism', 'Psychedelic Research in Science and Medicine (PRISM)', 'research', 'https://www.prism.org.au/',
  'An Australian charity, since 2011, that starts, coordinates and supports research into medicinal psychedelics.',
  ['psychedelic-researcher', 'clinical-research-coordinator', 'science-communicator'],
  P('research-team-project', 'published-work'), [], True, '', 'https://www.prism.org.au/', 'PRISM: home page'),
 ('mx', 'mucd', 'México Unido Contra la Delincuencia (drug policy program)', 'advocacy', 'https://www.mucd.org.mx/objetivos-politica-de-drogas/',
  'A Mexican nonprofit whose drug policy program does research, trains advocates and works on legislation and strategic litigation.',
  ['policy-advocate', 'drug-policy-attorney', 'policy-analyst', 'drug-policy-researcher'],
  P('policy-research-brief', 'organizing-campaign'), [], False, 'Site in Spanish.', 'https://www.mucd.org.mx/objetivos-politica-de-drogas/', 'MUCD: drug policy goals'),
 ('mx', 'nierika', 'Nierika A.C. (Instituto de Medicina Intercultural)', 'research', 'https://nierika.info/nosotros/',
  'A Mexican nonprofit researching and preserving Indigenous traditions with sacred plants, running clinical research protocols and proposing regulation.',
  ['ethnobotanist', 'psychedelic-researcher', 'equity-advocate', 'psychedelic-social-scientist'],
  P('benefit-sharing-research', 'research-team-project'), [], True, 'Site in Spanish.', 'https://nierika.info/nosotros/', 'Nierika A.C.: about us'),
 ('fr', 'societe-psychedelique', 'French Psychedelic Society (Société psychédélique française)', 'network', 'https://societepsychedelique.fr/fr',
  'A French association for scientific and cultural education on psychedelics, a hub for students and researchers, and a harm reduction community running integration circles and publishing a free harm reduction manual.',
  ['harm-reduction-educator', 'science-communicator', 'integration-coach', 'community-organizer', 'psychedelic-researcher'],
  P('organizing-campaign', 'published-work', 'peer-support-volunteer'), [], True, 'Site in French.', 'https://societepsychedelique.fr/fr', 'French Psychedelic Society: home page'),
 ('es', 'sempsi', 'Spanish Society of Psychedelic Medicine (Sociedad Española de Medicina Psicodélica)', 'professional_association', 'https://sempsi.org/',
  'A nonprofit society of clinicians and researchers promoting evidence-based therapeutic use of and research with psychedelics, with working groups on clinical practice, research, ethics and training.',
  ['psychiatrist', 'psychologist', 'psychedelic-researcher', 'psychedelic-assisted-therapist'],
  P('research-team-project', 'own-practice-supervision', 'teaching-project'), [], True, 'Site in Spanish. Membership has professional requirements.', 'https://sempsi.org/hazte-socio/', 'Spanish Society of Psychedelic Medicine: join'),
 ('it', 'simepsi', 'Italian Society of Psychedelic Medicine (Società Italiana di Medicina Psichedelica)', 'professional_association', 'https://www.simepsi.it/en/home/',
  'Italy\'s first scientific society for psychedelic medicine: research collaborations with clinical centers and universities, training for health professionals, regional and topic working groups.',
  ['psychiatrist', 'psychologist', 'psychedelic-researcher', 'psychedelic-assisted-therapist'],
  P('research-team-project', 'own-practice-supervision'), [], True, 'Full membership is for doctors, psychologists and researchers; others can join the community or collaborate.', 'https://www.simepsi.it/', 'Italian Society of Psychedelic Medicine: home page'),
 ('ie', 'irish-doctors-pat', 'Irish Doctors for Psychedelic Assisted Therapy', 'advocacy', 'https://www.idpat.ie/',
  'Doctors, researchers and psychotherapists in Ireland advocating for publicly funded psychedelic-assisted therapy and educating health workers and policy makers.',
  ['psychiatrist', 'policy-advocate', 'patient-advocate', 'psychologist'],
  P('policy-research-brief'), [], True, '', 'https://www.idpat.ie/', 'Irish Doctors for Psychedelic Assisted Therapy: home page'),
 ('ie', 'gh-research', 'GH Research', 'company', 'https://www.ghres.com/',
  'A Dublin-based clinical-stage drug developer running trials of inhaled mebufotenin for treatment-resistant depression.',
  ['drug-development-scientist', 'regulatory-affairs-specialist', 'clinical-research-associate', 'pharmacovigilance-specialist'],
  P('regulatory-quality-project', 'research-team-project'), [], True, '', 'https://investor.ghres.com/static-files/9497acf6-da6f-4daa-b2a6-0917d8b97441', 'GH Research: annual report (Form 20-F) for 2025'),
 ('fi', 'psyty', 'Finnish Association for Psychedelic Research (Psykedeelitutkimusyhdistys)', 'network', 'https://psyty.fi/en/main-page/',
  'A multidisciplinary association, run by volunteers, that promotes psychedelic research in Finland, holds an international conference every two years, trains health and social care professionals and keeps a database of theses.',
  ['psychedelic-researcher', 'science-communicator', 'event-producer', 'public-health-researcher'],
  P('research-team-project', 'organizing-campaign', 'teaching-project'), [], True, 'Site in Finnish and English.', 'https://psyty.fi/yhdistys/tavoitteet/', 'Finnish Association for Psychedelic Research: goals'),
 ('au', 'dancewize', 'DanceWize (Harm Reduction Victoria)', 'network', 'https://www.hrvic.org.au/dancewize',
  'Australia\'s original peer-run harm reduction and event care program at music festivals, with more than 200 trained volunteers; a sister program runs in New South Wales.',
  ['event-harm-reduction-worker', 'harm-reduction-educator', 'peer-support-specialist'],
  P('peer-support-volunteer'), [], False, 'Volunteers have lived or living experience and are trained in first aid and mental health first aid.', 'https://www.hrvic.org.au/dancewize', 'DanceWize (Harm Reduction Victoria): program page'),
]

# ---- Practicum and shadowing sites: clinics, practices and centers whose own pages say they take graduate
# students for practicum, internship or fellowship in psychedelic or ketamine-assisted care.
# Same tuple as WORLD_ORGS; PRACTICUM_FOR says which student programs each takes.
PRACTICUM_SITES = [
 ('us-co', 'intuitive-life-wellness', 'Intuitive Life Wellness', 'clinic', 'https://intuitivelifewellness.com/clinical-internship-practicum/',
  'A holistic psychotherapy practice in Lafayette, Colorado, whose supervisor works in psychedelic-assisted therapy, preparation and integration; takes paid practicum students and interns, in person or virtually in Colorado and New Mexico.',
  ['mental-health-counselor', 'clinical-social-worker', 'psychologist', 'integration-coach', 'psychedelic-assisted-therapist'],
  P('clinical-practicum-site'), [], True, 'Paid; at least 6 months; weekly individual supervision.', 'https://intuitivelifewellness.com/clinical-internship-practicum/', 'Intuitive Life Wellness: clinical internship and practicum'),
 ('us-il', 'myndfl', 'Myndfl', 'clinic', 'https://myndfl.space/counseling-internships/',
  'A trauma therapy practice in Northbrook, Illinois, with paid counseling practicum and internship placements; interns train in its ketamine-assisted psychotherapy method and observe sessions.',
  ['mental-health-counselor', 'ketamine-assisted-clinician', 'clinical-social-worker'],
  P('clinical-practicum-site'), [], True, 'Paid; two hours of supervision a week; coordinates with your school.', 'https://myndfl.space/counseling-internships/', 'Myndfl: counseling internships'),
 ('us-il', 'sana-healing-collective', 'Sana Healing Collective', 'clinic', 'https://sanahealingcollective.org/work-with-us',
  'A Chicago nonprofit offering talk therapy, ketamine-assisted psychotherapy and psychedelic integration; two advanced practicum places a year for doctoral psychology students, with co-therapy in ketamine sessions.',
  ['psychologist', 'ketamine-assisted-clinician', 'integration-coach'],
  P('clinical-practicum-site'), [], True, 'Follows the Chicago-area practicum application timeline; not able to supervise MSW students.', 'https://sanahealingcollective.org/work-with-us', 'Sana Healing Collective: work with us'),
 ('us-ca', 'access-to-doorways', 'Access to Doorways', 'clinic', 'https://access2doorways.com/practicum/',
  'An Oakland nonprofit with a practicum for pre-graduate students and a supervised ketamine-assisted psychotherapy practicum for licensed clinicians and post-graduates.',
  ['mental-health-counselor', 'ketamine-assisted-clinician', 'clinical-social-worker'],
  P('clinical-practicum-site'), [], True, '', 'https://access2doorways.com/practicum/', 'Access to Doorways: practicum'),
 ('us-mt', 'sub-rosa-therapy', 'Sub Rosa Therapy', 'clinic', 'https://www.subrosatherapy.com/accessibility-and-community-based-care',
  'A Bozeman, Montana practice offering ketamine-assisted psychotherapy, including group sessions, with internships for undergraduate and graduate students from Montana State University and other regional programs.',
  ['mental-health-counselor', 'ketamine-assisted-clinician', 'clinical-social-worker'],
  P('clinical-practicum-site'), [], True, '', 'https://www.subrosatherapy.com/accessibility-and-community-based-care', 'Sub Rosa Therapy: accessibility and community-based care'),
 ('us-az', 'tucson-counseling-associates', 'Tucson Counseling Associates', 'clinic', 'https://www.tucsoncounselingassociates.com/about/',
  'A group practice in Tucson, Arizona, with a ketamine-assisted psychotherapy clinic, an internship program and supervision for associate-level clinicians.',
  ['mental-health-counselor', 'ketamine-assisted-clinician', 'marriage-family-therapist'],
  P('clinical-practicum-site', 'formal-supervised-training'), [], True, '', 'https://www.tucsoncounselingassociates.com/about/', 'Tucson Counseling Associates: about'),
 ('us-tx', 'feelings-healers', 'The Feelings Healers', 'clinic', 'https://thefeelingshealers.com/',
  'A Houston-area psychotherapy and psychiatric practice offering ketamine-assisted psychotherapy, student practicum and internships, and supervision for licensed professional counselor associates.',
  ['mental-health-counselor', 'ketamine-assisted-clinician'],
  P('clinical-practicum-site', 'formal-supervised-training'), [], True, '', 'https://thefeelingshealers.com/', 'The Feelings Healers: home page'),
 ('us-or', 'portland-psychotherapy', 'Portland Psychotherapy and the Portland Institute for Psychedelic Science', 'clinic', 'https://portlandpsychotherapy.com/postdoctoral-fellowship-psychedelic-science/',
  'A research and training clinic in Portland, Oregon, running psychedelic clinical trials, with psychology practicum students, clinical and research postdoctoral fellowships, and volunteer research assistant roles.',
  ['psychologist', 'psychedelic-researcher', 'trial-session-therapist', 'clinical-research-coordinator'],
  P('clinical-practicum-site', 'research-fellowship-placement', 'research-team-project', 'formal-supervised-training'), [], True,
  'Research volunteers help with literature reviews, coding interviews, data and manuscripts.', 'https://www.pipsinstitute.com/scientific-research', 'Portland Institute for Psychedelic Science: research and get involved'),
 ('cz', 'psyon', 'Psyon', 'clinic', 'https://www.psyon.cz/en/education-and-collaboration/',
  'A Czech clinic working legally with psychedelics: a two-year training in psychedelic-assisted psychotherapy and clinical trials of MDMA, psilocybin and 5-MeO-DMT.',
  ['psychedelic-assisted-therapist', 'psychiatrist', 'psychologist', 'trial-session-therapist'],
  P('legal-setting-placement', 'own-practice-supervision', 'research-team-project'), [], True, '', 'https://www.psyon.cz/en/education-and-collaboration/', 'Psyon: education and collaboration'),
]
PRACTICUM_FOR = {
 'intuitive-life-wellness': ['counseling', 'social work', 'psychology'], 'myndfl': ['counseling'], 'sana-healing-collective': ['psychology'],
 'access-to-doorways': ['undergraduate', 'counseling'], 'sub-rosa-therapy': ['undergraduate', 'counseling', 'social work'],
 'tucson-counseling-associates': ['counseling', 'marriage and family therapy'], 'feelings-healers': ['counseling'],
 'portland-psychotherapy': ['psychology'],
}

# Existing vetted organizations that supply a project type (by hand).
TAG = {
 'organization:us-ny:nyu-cpm': ['clinical-practicum-site', 'research-team-project'],
 'organization:us-ny:nyu-research-training': ['research-fellowship-placement'],
 'organization:us-ga:emory-ehvp-fellowship': ['research-fellowship-placement', 'formal-supervised-training'],
 'organization:us-or:psilocybin-services': ['legal-setting-placement'],
 'organization:us-or:approved-training-programs': ['legal-setting-placement', 'own-practice-supervision'],
 'organization:us-co:natural-medicine-program': ['legal-setting-placement'],
 'organization:us-nm:medical-psilocybin-program': ['legal-setting-placement'],
 'organization:us-ga:emory-eptec': ['legal-setting-placement'],
 'organization:us-ny:columbia-pttp': ['legal-setting-placement', 'clinical-practicum-site'],
 'organization:us-ca:ciis-cert': ['legal-setting-placement'],
 'organization:us-ma:harvard-poplar': ['policy-research-brief'],
 'organization:us-wi:usona': ['research-team-project', 'regulatory-quality-project'],
 'organization:us:ccar': ['peer-support-volunteer'],
}
UPDATE = {
 'organization:us:chacruna': {'serves': W},
 'organization:us:zendo': {'serves': W},
 'organization:us:psychedelics-today': {'serves': W},
 'organization:es:iceers': {'serves': W, 'offers': P('benefit-sharing-research', 'policy-research-brief', 'peer-support-volunteer'), 'drop': P('research-team-project')},
 'organization:us:maps': {'serves': W, 'drop': P('research-team-project')},
 'organization:de:mind-foundation': {'serves': EU, 'offers': P('own-practice-supervision'), 'drop': P('research-team-project')},
}


def org(place, slug, name, kind, url, role, rel, offers, serves, careers, psy, notes, sid):
    bad = [x for x in rel if 'role:world:' + x not in roles]
    if bad:
        print('  unknown roles for', slug, bad)
    o = {'id': f'organization:{place}:{slug}', 'type': 'organization', 'name': name, 'kind': kind, 'url': url, 'role': role,
         'place': 'place:' + place, 'relatedTo': ['role:world:' + x for x in rel if 'role:world:' + x in roles],
         'offers': sorted(offers), 'psychedelic': psy, 'sources': [{'source': sid}], 'checked': TODAY}
    if serves:
        o['serves'] = serves
    if careers:
        o['careers'] = careers
    if notes:
        o['notes'] = notes
    return o


def source(place, slug, name, url):
    return {'id': f'source:{place}:{slug}', 'type': 'source', 'name': name, 'url': url, 'tier': 'primary',
            'kind': 'agency_page', 'retrieved': TODAY, 'place': 'place:' + place}


by_place = defaultdict(list)
for slug, name, kind, url, role, rel, offers, careers, psy, notes, (sslug, sname, surl) in US_ORGS:
    offers = [x if x.startswith('projecttype:') else 'projecttype:world:' + x for x in offers]
    by_place['us'] += [source('us', sslug, sname, surl),
                       org('us', slug, name, kind, url, role, rel, offers, US_SERVES.get(slug), careers, psy, notes, 'source:us:' + sslug)]
for pl, slug, name, kind, url, role, rel, offers, serves, psy, notes, surl, sname in WORLD_ORGS + PRACTICUM_SITES:
    o = org(pl, slug, name, kind, url, role, rel, offers, serves, None, psy, notes, f'source:{pl}:{slug}-home')
    if slug in PRACTICUM_FOR:
        o['practicumFor'] = PRACTICUM_FOR[slug]
    by_place[pl] += [source(pl, slug + '-home', sname, surl), o]
# Terms a member reads in these organizations' text.
TERMS = {'ie': [{'id': 'term:ie:gh', 'type': 'term', 'name': 'GH', 'stands': 'GH Research (the letters are part of the company name)',
                 'definition': 'Part of the name of GH Research, a Dublin drug developer.', 'place': 'place:ie',
                 'refs': ['organization:ie:gh-research'], 'sources': [{'source': 'source:ie:gh-research-home'}], 'checked': TODAY}]}
for pl, terms in TERMS.items():
    by_place[pl] += terms
for pl, recs in by_place.items():
    dump(recs, os.path.join(KB, 'records', pl, 'opportunity-organizations.json'))

# Existing organizations: hand-chosen offers (TAG) and serves (UPDATE, with offers to drop).
UPDATE = {k: v for k, v in UPDATE.items() if not k.startswith('organization:us:')}  # US ones: US_SERVES
for f in glob.glob(os.path.join(KB, 'records', '**', '*.json'), recursive=True):
    if f.endswith('opportunity-organizations.json'):
        continue
    data = json.load(open(f)); changed = False
    for r in data:
        if r.get('id') in TAG:
            r['offers'] = sorted(set(r.get('offers') or []) | set(P(*TAG[r['id']]))); changed = True
        if r.get('id') in UPDATE:
            u = UPDATE[r['id']]
            for k in ('serves', 'offers'):
                if k in u:
                    r[k] = sorted(set(r.get(k) or []) | set(u[k]))
            r['offers'] = sorted(set(r.get('offers') or []) - set(u.get('drop', [])))
            changed = True
    if changed:
        dump(data, f)
print(sum(len(v) for v in by_place.values()) // 2, 'organizations in', len(by_place), 'places')
