"""Project types: the kinds of hands-on experience that satisfy a route's experience requirements,
worked backwards from careers, and which part of IPN Connect supplies each one.

Supplies, the five parts of IPN Connect agreed Dec 17 2026 plus schooling and the member's own life:
  organization  organizations doing this work (automated, knowledge base)
  posted        recently posted jobs (automated feed)
  project       IPN live projects: U-PEP faculty, investigators, IPN teams (human in the loop)
  fellowship    the IPN Labs Fellowship (human in the loop)
  school        a degree, residency or training program (IPN directs, it doesn't build)
  self          something the member does in their own life or community

Writes records/world/project-types.json. Place-specific experience requirements (licensing hours,
residencies, practicums) join the type that describes them by rule, so new places are covered on rebuild.
"""
import json, re, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from common import KB, records, dump

TODAY = '2026-12-17'
R = records()
def srcs_of(reqs, n=3):
    out = []
    for q in reqs:
        for c in R[q].get('sources') or []:
            if c['source'] not in [o['source'] for o in out]:
                out.append({'source': c['source']})
    return out[:n] or [{'source': 'source:world:bls-ooh-statisticians'}]


def rq(slug):
    rid = 'requirement:world:' + slug
    assert rid in R, rid
    return rid


# supplies: which of the five components (plus schooling and the member's own life) can fill it
#   organization = organizations doing this work (automated, KB)
#   posted       = recently posted jobs and internships (automated feed)
#   project      = IPN live projects (U-PEP faculty, PIs, Labs, IPN teams; human in the loop)
#   fellowship   = IPN Labs Fellowship
#   school       = a degree, residency or training program (we direct, we don't build)
#   self         = something the member does in their own life or community
PT = [
 dict(slug='research-team-project', name='Research team project',
      field='research',
      satisfies=['research-assistant-position', 'crc-experience', 'acrp-experience', 'socra-experience', 'cra-path',
                 'cdm-experience', 'research-leadership', 'irb-experience'],
      does='Work on a study team under a principal investigator: screening and scheduling participants, entering and checking data, keeping study files and ethics board paperwork current.',
      deliverable='A clean dataset or study file you kept, plus a letter from the investigator saying what you did and for how many hours.',
      hours=[4, 10], months=[3, 12], supervisor='The study\'s principal investigator or coordinator',
      supplies=['project', 'fellowship', 'posted', 'organization'],
      hosts='Psychedelic research centers and trial sites; U-PEP faculty fellows in nursing, social work and psychology who run studies.',
      notes='Certification hours for clinical research coordinators must be paid work, so an unpaid project starts the road and a paid posting finishes it. Visiting-scholar or sponsored-researcher status lets non-students work on a university study.'),
 dict(slug='research-fellowship-placement', name='Funded research fellowship',
      field='research', satisfies=['research-fellowship'],
      does='A funded, mentored research year after a doctorate, building your own line of work in a psychedelic lab.',
      deliverable='First-author papers and a research plan for your own grants.',
      hours=[40, 40], months=[12, 36], supervisor='A faculty mentor',
      supplies=['fellowship', 'posted', 'organization', 'school'],
      hosts='Postdoctoral programs at psychedelic research centers (NYU, Emory, Mass General and others in this library).',
      notes='IPN directs members to these; the IPN Labs Fellowship is an earlier, lighter step.'),
 dict(slug='policy-research-brief', name='Policy or legal research brief',
      field='law-policy', satisfies=['drug-control-law', 'policy-experience'],
      does='Research how one psychedelic is scheduled and regulated in two places and write it up for a policy or law mentor to review.',
      deliverable='A four to eight page brief with citations to the laws themselves.',
      hours=[3, 6], months=[2, 4], supervisor='An attorney, policy staffer or law or public health professor',
      supplies=['project', 'organization', 'posted'],
      hosts='Drug policy nonprofits, the Psychedelic Bar Association\'s committees, law school psychedelic law programs, legislative offices.',
      notes='Briefs can feed IPN\'s own Find Your Pathway law records, so the member\'s work is used.'),
 dict(slug='regulatory-quality-project', name='Regulatory, safety or quality documentation project',
      field='pharmacology',
      satisfies=['regulatory-experience', 'compliance-experience', 'gmp-experience', 'pharmacovigilance-skills', 'industry-experience'],
      does='Under a regulatory, safety or quality professional, draft a regulatory landscape summary, a standard operating procedure or an adverse event case log template.',
      deliverable='A reviewed document the host can use, and a reference letter.',
      hours=[3, 8], months=[2, 6], supervisor='A regulatory affairs, drug safety or quality professional',
      supplies=['posted', 'project', 'organization'],
      hosts='Psychedelic drug developers and contract research organizations; licensed psilocybin manufacturers for compliance work.',
      notes='The certifications themselves count years of paid work, so most of this comes from jobs in the posted feed.'),
 dict(slug='organizing-campaign', name='Organizing a chapter, event or campaign',
      field='advocacy',
      satisfies=['organizing-experience', 'nonprofit-leadership', 'fundraising-experience', 'event-experience'],
      does='Start or lead a campus chapter, run an event, recruit volunteers or work on a campaign with an advocacy group.',
      deliverable='An event or campaign you ran, with numbers: who came, what changed, what was raised.',
      hours=[2, 6], months=[3, 12], supervisor='A chapter advisor or staff organizer',
      supplies=['organization', 'project', 'self'],
      hosts='Student drug policy chapters, drug policy and harm reduction nonprofits, IPN\'s own chapters and Community team.',
      notes=''),
 dict(slug='peer-support-volunteer', name='Peer support or harm reduction volunteer shifts',
      field='harm-reduction',
      satisfies=['event-volunteer-training', 'lived-or-community-experience'],
      does='Complete a group\'s volunteer training, then take shifts: on a psychedelic support line, in an event care space or at a drug checking table.',
      deliverable='Logged shifts and a reference from the volunteer coordinator.',
      hours=[2, 6], months=[3, 12], supervisor='The group\'s volunteer coordinator',
      supplies=['organization', 'self'],
      hosts='Psychedelic support lines, event peer support groups, drug checking and syringe services programs.',
      notes='Lived experience is the member\'s own; volunteering is how many connect it to the work.'),
 dict(slug='legal-setting-placement', name='Placement where psychedelic care is legal',
      field='facilitation',
      satisfies=['legal-psychedelic-setting', 'supervised-facilitation'],
      does='Supervised sessions or shadowing in a legal setting: a licensed service center, a state program or a clinical trial.',
      deliverable='Documented supervised sessions or practicum hours signed by your supervisor.',
      hours=[4, 12], months=[2, 6], supervisor='A licensed facilitator, clinician or trial therapist',
      supplies=['school', 'organization', 'posted', 'project'],
      hosts='Approved training programs with practicum, licensed service centers, state programs and trial sites.',
      notes='IPN can\'t place members in sessions itself; it directs them to programs and sites that can, and can broker clinical shadowing.'),
 dict(slug='clinical-practicum-site', name='Clinical practicum or shadowing at a psychedelic site',
      field='clinical',
      satisfies=['supervised-clinical-practice'],
      does='A graduate counseling, social work or nursing practicum, or shadowing, at a site offering ketamine or psychedelic care.',
      deliverable='Practicum hours your program accepts, signed by the site supervisor.',
      hours=[8, 20], months=[4, 12], supervisor='A licensed clinician at the site, approved by your school',
      supplies=['project', 'school', 'organization'],
      hosts='Ketamine clinics, trial sites and integration practices that will sign a school\'s practicum agreement.',
      notes='Raised in the Dec 17 meeting. Practicum sites are a new kind of organization record IPN can collect.'),
 dict(slug='formal-supervised-training', name='Residency, clinical pastoral education or post-degree supervision',
      field='clinical',
      satisfies=['psychiatry-residency', 'pharmacy-residency', 'psychiatric-pharmacy-experience', 'cpe', 'chaplain-hours',
                 'toxicology-experience', 'clinical-ethics-experience', 'coaching-experience'],
      does='The formal supervised training your profession requires, chosen where psychedelic work happens when you can.',
      deliverable='The hours or units your board counts.',
      hours=[20, 40], months=[6, 48], supervisor='Set by the program or board',
      supplies=['school', 'posted', 'organization'],
      hosts='Residency and training programs; this library points to the ones near psychedelic work.',
      notes='IPN directs here rather than building placements.'),
 dict(slug='own-practice-supervision', name='Personal practice and supervision',
      field='facilitation', satisfies=['own-practice-experience', 'faith-endorsement'],
      does='Keep your own practice and meet regularly with a supervisor or community that knows your work.',
      deliverable='An ongoing supervision relationship or community endorsement.',
      hours=[1, 3], months=[6, 24], supervisor='A senior practitioner or your tradition\'s leaders',
      supplies=['self', 'organization', 'school'],
      hosts='Training programs, professional associations and the member\'s own community.',
      notes=''),
 dict(slug='published-work', name='Published piece or production for a psychedelic outlet',
      field='media', satisfies=['portfolio', 'production-experience'],
      does='Pitch, write, design or produce a piece with an editor: an article, episode, graphic set or short video.',
      deliverable='A published clip with your name on it.',
      hours=[2, 6], months=[1, 3], supervisor='An editor or producer',
      supplies=['project', 'organization', 'posted'],
      hosts='Psychedelic news and culture outlets, nonprofit publications, IPN\'s Media team.',
      notes='IPN\'s Media team has open volunteer roles, which is an IPN-provided project today.'),
 dict(slug='benefit-sharing-research', name='Access and benefit-sharing research with source communities',
      field='advocacy', satisfies=['access-benefit-sharing'],
      does='Research what a plant or fungus project owes the communities it comes from, under the Nagoya Protocol and the source country\'s rules, with an organization that works with those communities.',
      deliverable='A short memo or a contribution to the host\'s program.',
      hours=[2, 5], months=[2, 4], supervisor='Program staff at the host, or an ethnobotany professor',
      supplies=['organization', 'project'],
      hosts='Reciprocity programs that fund Indigenous-led projects, ethnobotany societies, law and anthropology faculty.',
      notes=''),
 dict(slug='cultivation-skills', name='Cultivation or mycology practice',
      field='pharmacology', satisfies=['cultivation-skills', 'mycology-skills'],
      does='Learn sterile technique and cultivation through a mycological club, a course or a job at a licensed producer.',
      deliverable='Documented grows or lab work, and a reference.',
      hours=[2, 8], months=[3, 12], supervisor='An experienced cultivator or lab lead',
      supplies=['organization', 'posted', 'school'],
      hosts='Mycological societies and their local clubs; licensed manufacturers in states with legal programs.',
      notes='Growing psilocybin mushrooms is legal only inside licensed programs; clubs teach the legal mycology skills.'),
 dict(slug='teaching-project', name='Teaching or curriculum project',
      field='education', satisfies=['teaching-experience'],
      does='Build and deliver a talk, workshop or course module, or help a faculty member put psychedelic content into a course.',
      deliverable='A delivered session or module, with attendee feedback.',
      hours=[2, 5], months=[1, 4], supervisor='A faculty member or program lead',
      supplies=['project', 'organization'],
      hosts='U-PEP faculty fellows adding psychedelic content to nursing, social work, counseling and medical courses; IPN events.',
      notes='U-PEP\'s faculty are building curriculum now, a natural fit for student help.'),
 dict(slug='translation-project', name='Translation project',
      field='media', satisfies=['language-fluency'],
      does='Translate materials for a psychedelic organization working across languages, reviewed by a fluent speaker.',
      deliverable='A published translation with credit.',
      hours=[2, 5], months=[1, 3], supervisor='An editor fluent in both languages',
      supplies=['project', 'organization'],
      hosts='Organizations publishing in more than one language; IPN for its own resources.',
      notes=''),
]

# Place-specific experience requirements (state and provincial licensing hours, residencies, practicums)
# join the project type that describes them, so every experience step in every place says what counts.
EXPK = {'experience_hours', 'supervised_hours', 'practicum', 'position', 'supervision', 'affiliation', 'fellowship', 'other'}
used = {st['requirement'] for r in R.values() if r['type'] == 'route' for st in r['steps']}
named = {rq(x) for p in PT for x in p['satisfies']}
extra = {}
SKIP = re.compile(r'eligib|basics|malpractice|notification|interview|invitation|license$|unrestricted|certification board|within five years|rems|recovery|diagnosis|diploma|age 1|age 2', re.I)
for q in sorted(used):
    r = R.get(q)
    if not r or r['kind'] not in EXPK or q in named or q.startswith('requirement:world:'):
        continue
    text = (r['id'] + ' ' + r['name']).lower()
    if SKIP.search(r['id'] + ' ' + r['name']):
        continue
    if r['kind'] == 'fellowship':
        slug = 'research-fellowship-placement'
    elif 'protocol' in text and ('schedule-i' in text or 'ethics committee' in text or 'treatment-protocol' in text):
        slug = 'research-team-project'
    elif re.search(r'peer|cprs|cpss|crps|crss|prss|kcps|cpsrp|ccpss|psc-hours|\bprs|-prs', text):
        slug = 'peer-support-volunteer'
    elif q == 'requirement:us-or:practicum':
        slug = 'legal-setting-placement'
    elif r['kind'] == 'practicum':
        slug = 'clinical-practicum-site'
    elif r['kind'] == 'other':
        continue
    else:
        slug = 'formal-supervised-training'
    extra.setdefault(slug, []).append(q)

pt_recs = []
for p in PT:
    sat = [rq(s) for s in p['satisfies']] + extra.get(p['slug'], [])
    rec = {
        'id': 'projecttype:world:' + p['slug'], 'type': 'projecttype', 'name': p['name'], 'place': 'place:world',
        'field': p['field'], 'satisfies': sat, 'does': p['does'], 'deliverable': p['deliverable'],
        'hoursPerWeek': {'low': p['hours'][0], 'high': p['hours'][1]}, 'months': {'low': p['months'][0], 'high': p['months'][1]},
        'supervisor': p['supervisor'], 'supplies': p['supplies'], 'hosts': p['hosts'],
        'sources': srcs_of([rq(x) for x in p['satisfies']]), 'checked': TODAY, 'recheckDays': 180,
    }
    if p['notes']:
        rec['notes'] = p['notes']
    pt_recs.append(rec)
dump(pt_recs, os.path.join(KB, 'records', 'world', 'project-types.json'))

print(len(pt_recs), 'project types')
