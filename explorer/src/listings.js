// Open Projects layer for Find Your Pathway.
// Ported from IPN Labs' Open Projects prototype (Shyam Dhulashia, v0.2): the listing standard checker,
// qualification matching and closing rules. Tags are Find Your Pathway's: roles, fields and places.
const OpenProjects = (() => {
  const DAY = 864e5;
  const day = s => new Date(s + 'T00:00:00Z').getTime();
  const STAGES = ['Curious Explorer', 'Pathway Seeker', 'Emerging Specialist', 'Professional in Psychedelics'];
  const TYPES = { research: 'Research assistance', clinical: 'Clinical', support: 'Peer support and harm reduction', events: 'Events and conferences', communications: 'Writing, translation and communications', operations: 'Operations', policy: 'Policy', job: 'Paid job' };
  const QUALS = { none: 'No experience needed', age18: '18 or older', coursework: 'Research methods or statistics coursework', bachelor: "Bachelor's degree (any field)", grad: 'In or finished a graduate program', license: 'Active clinical license (e.g. LMHC, LCSW, PsyD, MD, NP)', hsp: 'Human subjects training (e.g. CITI)', peer: 'Peer support or harm reduction training', python: 'Python or R', qual: 'Qualitative coding experience', lang: 'A second language', bgcheck: 'Willing to complete a background check' };
  const SELF = new Set(['age18', 'bgcheck', 'lang', 'python', 'qual', 'coursework', 'hsp', 'peer']);
  // Which steps of a route a listing helps with (same idea as the engine's OPP_STEP_KINDS).
  const STEP_KINDS = {
    research: ['research_experience', 'position', 'experience_hours', 'fellowship', 'publication'],
    clinical: ['practicum', 'supervised_hours', 'experience_hours', 'position'],
    support: ['volunteer', 'training_program', 'practicum', 'experience_hours', 'position'],
    events: ['volunteer', 'experience_hours'],
    communications: ['position', 'experience_hours', 'publication', 'skill'],
    operations: ['position', 'experience_hours'],
    policy: ['position', 'experience_hours', 'skill'],
    job: ['position', 'experience_hours', 'supervised_hours']
  };
  const HUMAN = /participant|patient|interview|survey|client|visit/i;
  function stageFromReq(req) { if (req.includes('license')) return [3]; if (req.includes('grad')) return [2, 3]; if (req.some(q => ['bachelor', 'coursework', 'python', 'qual', 'hsp'].includes(q))) return [1, 2]; return [0, 1]; }

  // The listing standard (Open Projects brief). Returns the cleaned listing, what was fixed,
  // what needs a person, notes worth a look, and a status: live, soon, held, review, paused, closed.
  function check(raw, today) {
    const x = JSON.parse(JSON.stringify(raw)), fix = [], need = [], note = [];
    let status = 'live';
    x.req = x.req || []; x.pref = x.pref || []; x.roles = x.roles || [];
    const now = day(today);
    if ((x.component || (x.src === 'wip' ? 'posted' : 'project')) === 'posted') {
      x.stage = /post ?doc|fellow/i.test(x.title) ? [2, 3] : /senior|head of|physician|liaison|founding|therapist/i.test(x.title) ? [3] : [2];
      fix.push('Stage suggested from the job title');
      const age = Math.round((now - day(x.readOn)) / DAY);
      if (age > 30) { status = 'paused'; fix.push(`Hidden: copy is ${age} days old; waiting for a fresh feed`); }
    } else {
      if (x.req.includes('none') && x.req.length > 1) { x.req = x.req.filter(q => q !== 'none'); fix.push('Removed "No experience needed": other requirements are listed'); }
      const dup = x.pref.filter(q => x.req.includes(q)); if (dup.length) { x.pref = x.pref.filter(q => !x.req.includes(q)); fix.push('Removed nice-to-haves that are already required'); }
      if ((x.ethics !== 'na' || (HUMAN.test(x.desc || '') && x.type === 'research')) && !x.req.includes('hsp') && !x.req.includes('license')) { x.req.push('hsp'); fix.push('Added "Human subjects training": the work involves study participants or their data (host to confirm)'); }
      if (x.mode !== 'remote' && x.type === 'support' && !x.req.includes('age18')) { x.req.push('age18'); fix.push('Added "18 or older" for in-person support work'); }
      if (!x.req.length) need.push('List requirements, or tick "No experience needed"');
      if (x.req.includes('lang') && !x.lang) need.push('Say which language is needed');
      if (!x.stage || !x.stage.length) { x.stage = stageFromReq(x.req); fix.push('Stage suggested from the requirements: ' + x.stage.map(s => STAGES[s]).join(', ')); }
      if (!x.roles.length) need.push('Tag at least one Find Your Pathway career');
      if (x.type === 'clinical' && HUMAN.test(x.desc || '') && !x.req.includes('license') && !x.supervisor) need.push('Clinical contact needs a license requirement or a licensed supervisor');
      if (!x.pay && (x.req.includes('license') || x.req.includes('grad')) && x.hours > 5) note.push('Asks a lot for unpaid work: consider a stipend or fewer hours');
      if (!x.pay && x.req.length >= 4) note.push('Long requirement list for unpaid work: could shut out newer members');
      if (!(x.projectTypes || []).length) note.push('Name the kind of experience it gives, so it shows up on the route steps that need it');
      if (!x.desc) need.push('Describe the deliverable');
      if (!x.weeks) need.push('Add a fixed length');
      if (!x.pay && x.hours > 10 && !x.timeText) need.push(`${x.hours} unpaid hours a week is over the 10-hour cap`);
      if (!x.credit) need.push('State what the member gets back');
      if (!x.supervisor) need.push('Name a supervisor');
      if (x.ethics === 'pending') need.push('Ethics approval pending: hold until approved');
      if (x.mode !== 'remote' && !x.place) need.push('Add a place for in-person work');
      const ageDays = Math.round((now - day(x.posted)) / DAY), closeIn = Math.round((day(x.closes) - now) / DAY);
      x.closeIn = closeIn;
      if (closeIn < 0) { status = 'closed'; fix.push('Closed: the closing date passed'); }
      else if (ageDays > 60) { status = 'paused'; fix.push(`Paused: posted ${ageDays} days ago; renewal asked of host`); }
      else if (x.review && x.review !== 'approved') status = 'review';
      else if (need.length) status = 'held';
      else if (closeIn <= 7) status = 'soon';
    }
    return { x, fix, need, note, status };
  }
  const visible = r => r.status === 'live' || r.status === 'soon';

  // What a student's Build-my-route answers say they already have, in the listing standard's terms.
  function haveFrom(degree, holdsLicense) {
    const h = new Set(['none']);
    if (['bachelors', 'masters', 'doctorate'].includes(degree)) h.add('bachelor');
    if (['masters', 'doctorate'].includes(degree)) h.add('grad');
    if (holdsLicense) h.add('license');
    return h;
  }
  const missing = (x, have) => x.req.filter(q => !have.has(q) && !SELF.has(q));
  const toConfirm = (x, have) => x.req.filter(q => !have.has(q) && SELF.has(q));

  // Listings for one route: in the student's chain of places (or remote and open to it),
  // ranked like the engine's opportunity tiers: names the role, a related role, then the same field.
  // roleInfo(id) -> {field, also, related}; chainIds are bare place ids (us-fl, us, world).
  // The five parts of IPN Connect, plus schooling and the member's own life, in member words.
  const COMPONENTS = {
    organization: 'Organizations doing this work', posted: 'Recently posted jobs', project: 'IPN live projects',
    fellowship: 'IPN Labs Fellowship', school: 'A degree, residency or training program', self: 'Your own life and community',
  };
  function forRoute(results, roleId, chainIds, have, roleInfo, wanted) {
    const want = new Set(wanted || []);
    const role = roleInfo(roleId) || {};
    const rel = new Set(role.related || []), roleField = new Set([role.field, ...(role.also || [])]);
    const ch = chainIds.map(c => String(c).replace(/^place:/, ''));
    const inPlace = x => x.mode === 'remote' ? (!x.remoteIn || ch.includes(x.remoteIn)) : ch.includes(x.place);
    const out = [];
    for (const r of results) {
      if (!visible(r) || !inPlace(r.x)) continue;
      const roles = r.x.roles;
      const gives = (r.x.projectTypes || []).some(t => want.has(t));
      const tier = roles.includes(roleId) ? 1 : (roles.some(i => rel.has(i)) || gives) ? 2 : roles.some(i => roleField.has((roleInfo(i) || {}).field)) ? 3 : 0;
      if (!tier) continue;
      out.push({ ...r, tier, missing: missing(r.x, have), confirm: toConfirm(r.x, have) });
    }
    return out.sort((a, b) => a.tier - b.tier || a.missing.length - b.missing.length || ((a.x.component === 'posted') - (b.x.component === 'posted')) || a.x.title.localeCompare(b.x.title));
  }
  // A listing that gives the experience a step needs goes on every such step; otherwise on the first open step of a matching kind.
  function attach(steps, list) {
    const by = {};
    for (const l of list) {
      const pts = l.x.projectTypes || [];
      const fit = steps.filter(s => s.status !== 'done' && (s.projectTypes || []).some(t => pts.includes(t)));
      if (fit.length) { for (const s of fit) (by[s.record] = by[s.record] || []).push(l); continue; }
      const kinds = STEP_KINDS[l.x.type] || [];
      const s = steps.find(s => s.status !== 'done' && kinds.includes(s.kind));
      if (s) (by[s.record] = by[s.record] || []).push(l);
    }
    return by;
  }
  return { STAGES, TYPES, QUALS, COMPONENTS, check, visible, haveFrom, missing, toConfirm, forRoute, attach };
})();
if (typeof module !== 'undefined') module.exports = OpenProjects;
