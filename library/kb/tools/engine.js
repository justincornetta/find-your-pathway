/* Pathway engine, JavaScript port of library/kb/tools/engine.py. Same rules, same output shape.
   Kept in step with the Python by explorer/parity.js, which compares both on many role and place pairs. */
const PathEngine = (() => {
  const KIND_ORDER = ["typical", "original", "alternative", "career_change", "provisional", "military",
    "waiver", "grandfather", "endorsement", "reciprocity", "upgrade"];
  const WAIVER_KINDS = new Set(["waiver", "military", "provisional"]);
  const ONE_TIME_STAGES = new Set(["application", "exam", "training", "initial_license"]);
  const ONGOING_STAGES = new Set(["renewal"]);
  const ZERO_TIME_KINDS = new Set(["exam", "application", "background_check", "age", "first_aid"]);
  const ONGOING_KINDS = new Set(["continuing_education"]);
  const ALONGSIDE_KINDS = new Set(["skill", "other", "affiliation"]);
  const DEGREE_LEVELS = { high_school: 1, associate: 2, bachelors: 3, masters: 4, doctorate: 5 };
  const DEGREE_WORDS = [
    ["doctorate", /\b(doctor|doctoral|doctorate|ph\.?d|psy\.?d|m\.?d\.?|juris doctor|j\.?d\.?|medical degree|law degree|pharm\.?d|pharmacy degree|research degree)\b/],
    ["masters", /\bmaster/],
    ["bachelors", /\bbachelor|\bundergraduate degree|\bfirst degree|\bhonours degree/],
    ["associate", /\bassociate degree|\bassociate's/],
    ["high_school", /\bhigh school|\bsecondary school|\bdiploma or equivalent|\bged\b/],
  ];
  const STOP = new Set(["a", "an", "the", "in", "of", "or", "and", "related", "field", "degree", "any", "with", "for", "to", "from",
    "accredited", "approved", "program", "programme", "science", "sciences", "studies", "equivalent"]);
  const OPP_STEP_KINDS = {
    school: ["degree", "coursework", "training_program"],
    training_program: ["training_program", "coursework", "practicum", "continuing_education"],
    accreditor: ["degree", "coursework", "training_program"],
    research: ["research_experience", "position", "experience_hours", "fellowship", "publication"],
    research_center: ["research_experience", "position", "experience_hours", "fellowship", "publication"],
    employer: ["position", "experience_hours", "supervised_hours", "practicum", "volunteer"],
    clinic: ["position", "experience_hours", "supervised_hours", "practicum", "research_experience"],
    company: ["position", "experience_hours"],
    funder: ["fellowship", "research_experience"],
  };
  const REPLACED_KINDS = new Set(["supervised_hours", "experience_hours", "practicum", "supervision"]);
  const LEVEL_RANK = { secondary: 0, associate: 1, bachelors: 2, graduate: 3, professional: 4, medicine: 4 };
  const LICENSING_EXAM = /national|clinical|ic&rc|\bnce\b|ncmhce|eppp|aswb|naplex|written|licens|certification exam|state (psychotherapy |licensing )?exam|naadac|\bcap exam|addictions therapist exam/i;
  const SHOW_FIRST = 5, OTHER_ROUTES = 2;
  const WORK_YEAR_HOURS = 2087, WORK_YEAR_SOURCE = "source:world:opm-2087-hours";
  const UNBUILT_NAMES = { "ca-sk": "Saskatchewan", "ca-nl": "Newfoundland and Labrador", "ca-nt": "Northwest Territories", "ca-nu": "Nunavut", "ca-yt": "Yukon" };

  // Python's round(): halves go to the even neighbour.
  const pyRound = (x, nd = 0) => {
    const m = Math.pow(10, nd), v = x * m, f = Math.floor(v), d = v - f;
    let r;
    if (Math.abs(d - 0.5) < 1e-9) r = (f % 2 === 0) ? f : f + 1; else r = Math.round(v);
    return r / m;
  };
  const seg = p => p.split(":").slice(1).join(":");
  const has = (o, k) => o != null && Object.prototype.hasOwnProperty.call(o, k);
  const lower = s => (s || "").toLowerCase();
  const cmp = (a, b) => a < b ? -1 : a > b ? 1 : 0;
  const cmpTuple = (a, b) => { for (let i = 0; i < Math.max(a.length, b.length); i++) { const c = cmp(a[i], b[i]); if (c) return c; } return 0; };

  function chain(recs, placeId) {
    const out = []; let cur = placeId;
    while (cur && has(recs, cur)) { out.push(cur); cur = recs[cur].parent; }
    if (!out.includes("place:world") && has(recs, "place:world")) out.push("place:world");
    const eu = recs["place:eu"];
    if (eu && out.some(p => (eu.members || []).includes(p))) out.splice(out.length - 1, 0, "place:eu");
    return out;
  }
  const depth = (ch, p) => ch.includes(p) ? ch.length - ch.indexOf(p) : -1;

  function stale(rec, kb, today) {
    if (!rec.checked) return false;
    let days = rec.recheckDays;
    if (days == null) { const cyc = (kb.recheck || {}).days || {}; days = rec.psychedelic ? cyc.psychedelic : cyc[rec.type]; }
    if (!days) return false;
    const d = new Date(rec.checked + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() + days);
    return d < today;
  }
  function cite(recs, rec) {
    const out = [];
    for (const c of rec.sources || []) {
      const s = recs[c.source];
      if (s) out.push({ id: s.id, name: s.name ?? null, url: s.url ?? null, tier: s.tier ?? null, locator: c.locator ?? null });
    }
    return out;
  }
  function line(recs, kb, today, rec, extra) {
    const d = { record: rec.id, name: rec.name ?? null, sources: cite(recs, rec), checked: rec.checked ?? null, stale: stale(rec, kb, today) };
    d.secondary = d.sources.some(s => s.tier === "secondary");
    return Object.assign(d, extra || {});
  }
  function degreeLevel(text) {
    const t = lower(text);
    for (const [lvl, pat] of DEGREE_WORDS) if (pat.test(t)) return lvl;
    return null;
  }
  function lowestDegreeLevel(text) {
    const t = lower(text);
    const found = DEGREE_WORDS.filter(([, pat]) => pat.test(t)).map(([l]) => l);
    if (!found.length) return null;
    return found.reduce((a, b) => DEGREE_LEVELS[b] < DEGREE_LEVELS[a] ? b : a);
  }
  function fieldWords(text) {
    const m = lower(text).match(/\b(?:in|of)\s+(.+)$/);
    if (!m) return new Set();
    return new Set((m[1].match(/[a-z]+/g) || []).filter(w => !STOP.has(w) && w.length > 2));
  }
  function studentNote(text) {
    if (!text) return null;
    const keep = text.split(/(?<=[.])\s+/).filter(x => !x.includes("place layer"));
    return keep.join(" ").trim() || null;
  }
  function parentOfUnbuilt(recs, placeId) {
    let s = seg(placeId);
    while (s.includes("-")) { s = s.slice(0, s.lastIndexOf("-")); if (has(recs, "place:" + s)) return "place:" + s; }
    return "place:world";
  }
  const unbuiltName = p => UNBUILT_NAMES[seg(p)] || seg(p).toUpperCase();
  function expired(recs, route) {
    for (const r of Object.values(recs))
      if (r.type === "rule" && (r.governs || []).includes(route.id) && ["expired", "repealed", "struck_down"].includes(r.status)) return true;
    return false;
  }
  function status(q, degrees, holds) {
    const kind = q.kind;
    if (kind === "degree") {
      const need = degreeLevel(q.name || "") || lowestDegreeLevel(q.summary || "");
      if (!need) return ["open", null];
      const best = degrees.filter(d => (DEGREE_LEVELS[d[0]] || 0) >= DEGREE_LEVELS[need]);
      if (!best.length) return ["open", null];
      const want = fieldWords(q.name || "");
      if (!want.size || need === "high_school") return ["done", null];
      if (best.some(d => d[1] && [...fieldWords("in " + (d[1] || ""))].some(w => want.has(w)))) return ["done", null];
      if (best.some(d => DEGREE_LEVELS[d[0]] > DEGREE_LEVELS[need]) && (need === "high_school" || need === "associate")) return ["done", null];
      return ["check", "You have a degree at this level. Check with the issuer that its field counts."];
    }
    if (kind === "holds_credential") {
      const opts = [...(q.refs || []), ...(q.anyOf || [])];
      return opts.some(o => holds.has(o)) ? ["done", null] : ["open", null];
    }
    return ["open", null];
  }
  function typical(q, ch) {
    let best = null, bestD = -1;
    for (const e of q.typicalTime || []) {
      const places = e.places;
      if (!places || !places.length) { if (bestD < 0) { best = e; bestD = 0; } continue; }
      for (const p of places) if (ch.includes(p)) { const d = ch.length - ch.indexOf(p); if (d > bestD) { best = e; bestD = d; } }
    }
    return best;
  }
  function time(q, ch) {
    const kind = q.kind;
    if (ONGOING_KINDS.has(kind)) return { ongoing: true };
    const qt = q.quantity || {}, unit = qt.unit, val = qt.value;
    let out = null;
    if (unit === "years") out = { low: val * 12, high: val * 12, basis: "record" };
    else if (unit === "months") out = { low: val, high: val, basis: "record" };
    else if (unit === "hours" && qt.cap) {
      const per = { week: 52 / 12, month: 1, year: 1 / 12 }[qt.cap.per];
      if (per) { const m = val / (qt.cap.value * per); out = { low: m, high: Math.max(m, val / WORK_YEAR_HOURS * 24), basis: "hours_cap", sources: [WORK_YEAR_SOURCE] }; }
    } else if (unit === "hours" && ["supervised_hours", "experience_hours", "practicum", "volunteer", "training_program", "coursework"].includes(kind)) {
      out = { low: val / WORK_YEAR_HOURS * 12, high: val / WORK_YEAR_HOURS * 24, basis: "hours", sources: [WORK_YEAR_SOURCE], note: "Assumes full-time to half-time work." };
    }
    const span = qt.minimumSpan;
    if (span) {
      const floor = span.value * (span.unit === "years" ? 12 : 1);
      out = out || { low: floor, high: floor, basis: "record" };
      out.low = Math.max(out.low, floor); out.high = Math.max(out.high, floor);
    }
    if (!out) {
      const e = typical(q, ch);
      if (e) { const k = e.unit === "years" ? 12 : 1; out = { low: e.low * k, high: e.high * k, basis: "typical", sources: e.sources.map(c => c.source), note: e.note ?? null }; }
    }
    if (out) { out.low = pyRound(out.low, 1); out.high = pyRound(out.high, 1); return out; }
    if (ZERO_TIME_KINDS.has(kind) || unit === "age" || unit === "score") return { none: true };
    if (ALONGSIDE_KINDS.has(kind) || q.timing === "alongside") return { alongside: true };
    return { varies: true };
  }
  const half = x => pyRound(x * 2) / 2;
  const yr = x => String(Number(x));
  function about(lowM, highM) {
    if (highM < 12) {
      const lo = pyRound(lowM), hi = pyRound(highM);
      if (hi <= 1) return hi < 1 ? "under a month" : "about a month";
      return lo === hi ? `about ${hi} months` : `about ${Math.max(lo, 1)}–${hi} months`;
    }
    let lo = half(lowM / 12); const hi = half(highM / 12);
    lo = Math.max(lo, 0.5);
    if (lo === hi) return `about ${yr(hi)} year` + (hi === 1 ? "" : "s");
    return `about ${yr(lo)}–${yr(hi)} years`;
  }
  function totalTime(steps) {
    const byOrder = new Map(); const notCounted = [];
    for (const s of steps) {
      if (s.status === "done" || s.optional) continue;
      const t = s.time;
      if (t.varies) notCounted.push(s.record);
      else if (has(t, "low")) { const [lo, hi] = byOrder.get(s.order) || [0, 0]; byOrder.set(s.order, [Math.max(lo, t.low), Math.max(hi, t.high)]); }
    }
    let low = 0, high = 0; for (const [a, b] of byOrder.values()) { low += a; high += b; }
    low = pyRound(low, 1); high = pyRound(high, 1);
    return { lowMonths: low, highMonths: high, text: high ? about(low, high) : null, notCounted, excludes: "done and optional steps" };
  }
  const r100 = x => Math.floor(x / 100 + 0.5) * 100;
  // Typical tuition for the open degree steps (see _school in engine.py). Never part of the "at least" fees.
  function school(recs, kb, today, steps, ch) {
    const tuition = {};
    for (const t of Object.values(recs)) if (t.type === "tuition") (tuition[t.level] || (tuition[t.level] = [])).push(t);
    const items = [], missing = [], byOrder = new Map();
    for (const s of steps) {
      const q = recs[s.record];
      if (s.status === "done" || s.optional || q.kind !== "degree") continue;
      const tl = q.tuitionLevel || [];
      if (tl.length === 1 && tl[0] === "secondary") continue;
      const levels = tl.filter(l => l !== "secondary");
      let found = levels.map(lv => {
        let best = null, bestD = -1;
        for (const t of tuition[lv] || []) if (ch.includes(t.place)) { const d = ch.length - ch.indexOf(t.place); if (d > bestD) { best = t; bestD = d; } }
        return best;
      });
      // Associate degrees exist mainly in North American systems: where none is recorded, an
      // "associate's or bachelor's" step takes the cost of the other levels it allows.
      if (levels.includes("associate") && levels.length > 1) {
        const i = levels.indexOf("associate");
        if (!found[i] && found.some((f, j) => j !== i && f)) { levels.splice(i, 1); found = found.filter((_, j) => j !== i); }
      }
      if (!levels.length || !found.every(Boolean) || new Set(found.map(t => t.currency)).size !== 1) {
        missing.push(line(recs, kb, today, q, { levels })); continue;
      }
      const cur = found[0].currency;
      const lowY = Math.min(...found.map(t => t.low)), highY = Math.max(...found.map(t => t.high));
      const tm = s.time; let low = null, high = null;
      if ("low" in tm) {
        low = r100(lowY * tm.low / 12); high = r100(highY * tm.high / 12);
        const k = s.order + "\u0000" + cur; const [lo, hi] = (byOrder.get(k) || { v: [0, 0] }).v;
        byOrder.set(k, { order: s.order, cur, v: [Math.max(lo, low), Math.max(hi, high)] });
      }
      items.push(line(recs, kb, today, q, {
        levels, currency: cur, perYear: { low: lowY, high: highY },
        months: "low" in tm ? { low: tm.low, high: tm.high } : null, low, high,
        tuition: found.map(t => line(recs, kb, today, t, { level: t.level, basis: t.basis, year: t.year })),
      }));
    }
    const totals = {};
    for (const g of [...byOrder.values()].sort((a, b) => a.order - b.order || (a.cur < b.cur ? -1 : a.cur > b.cur ? 1 : 0))) {
      const t = totals[g.cur] || (totals[g.cur] = [0, 0]); t[0] += g.v[0]; t[1] += g.v[1];
    }
    const about = {}; for (const c of Object.keys(totals).sort()) about[c] = { low: totals[c][0], high: totals[c][1] };
    return { items, missing, about };
  }
  function fees(recs, kb, today, mainRoutes, steps, holds) {
    const openExam = new Set(), doneExam = new Set();
    for (const s of steps) {
      const q = recs[s.record]; const target = s.status !== "done" ? openExam : doneExam;
      for (const r of q.refs || []) if (r.startsWith("exam:")) target.add(r);
    }
    const targets = new Set();
    for (const r of mainRoutes) { targets.add(r.id); if (r.credential && !holds.has(r.credential)) targets.add(r.credential); }
    openExam.forEach(x => targets.add(x));
    const ids = new Set();
    for (const r of mainRoutes) (r.fees || []).forEach(x => ids.add(x));
    for (const f of Object.values(recs)) if (f.type === "fee" && targets.has(f.for)) ids.add(f.id);
    const groups = new Map();
    for (const fid of [...ids].sort()) {
      const f = recs[fid];
      if (!f || doneExam.has(f.for) || holds.has(f.for)) continue;
      const key = [f.for, f.stage, f.per].map(x => x == null ? "None" : String(x));
      const k = key.join("\u0000");
      if (!groups.has(k)) groups.set(k, { key, raw: [f.for ?? null, f.stage ?? null, f.per ?? null], fs: [] });
      groups.get(k).fs.push(f);
    }
    const oneTime = [], ongoing = [], other = [], totals = {};
    for (const g of [...groups.values()].sort((a, b) => cmpTuple(a.key, b.key))) {
      const [, stage, per] = g.raw; const fs = g.fs;
      const amts = fs.map(f => f.amount).sort((a, b) => a - b);
      const cur = fs[0].currency ?? null;
      const item = line(recs, kb, today, fs[0], {
        stage, per, currency: cur, low: amts[0], high: amts[amts.length - 1], records: fs.map(f => f.id),
        waivedIf: fs.filter(f => f.waivedIf).map(f => f.waivedIf),
        audiences: [...new Set(fs.map(f => f.audience || "everyone"))].sort(), retakeNote: per === "attempt",
      });
      item.stale = fs.some(f => stale(f, kb, today));
      if (ONE_TIME_STAGES.has(stage) && (per === "once" || per === "attempt" || per == null)) {
        oneTime.push(item); const t = totals[cur] || (totals[cur] = [0, 0]); t[0] += amts[0]; t[1] += amts[amts.length - 1];
      } else if (ONGOING_STAGES.has(stage) || per === "year" || per === "period") ongoing.push(item);
      else other.push(item);
    }
    const unpublished = [];
    for (const qn of Object.values(recs)) {
      if (qn.type === "question" && qn.status === "open" && (qn.about || []).some(a => targets.has(a))
        && /fee|cost|dues|price/.test(lower(qn.id + " " + (qn.name || ""))))
        unpublished.push(line(recs, kb, today, qn, { askOf: qn.askOf ?? null, askOfName: (recs[qn.askOf || ""] || {}).name ?? null }));
    }
    const atLeast = {}; for (const [c, v] of Object.entries(totals)) atLeast[c] = { low: v[0], high: v[1] };
    return { oneTime, ongoing, other, atLeast, unpublished };
  }
  // Project types that satisfy a requirement: what hands-on experience counts, and who can supply it.
  let PT_INDEX = null, PT_RECS = null;
  function projectTypesFor(recs, reqId) {
    if (PT_RECS !== recs) {
      PT_INDEX = {}; PT_RECS = recs;
      for (const p of Object.values(recs)) if (p.type === "projecttype")
        for (const q of p.satisfies || []) (PT_INDEX[q] = PT_INDEX[q] || []).push(p.id);
    }
    return (PT_INDEX[reqId] || []).slice().sort(cmp);
  }
  function opportunities(recs, kb, today, R, ch, steps) {
    const local = ch.filter(p => p !== "place:world" && p !== "place:eu");
    const related = new Set(R.related || []); const field = R.field;
    const wanted = new Set(); for (const s of steps) if (s.status !== "done") for (const pt of s.projectTypes || []) wanted.add(pt);
    const offersWanted = o => (o.offers || []).some(x => wanted.has(x));
    const fld = rid => (recs[rid] || {}).field;
    const tier = o => {
      const rel = o.relatedTo || [];
      if (rel.includes(R.id)) return 1;
      if (rel.some(x => related.has(x)) || offersWanted(o)) return 2;
      if (rel.some(x => fld(x) === field)) return 3;
      return 4;
    };
    // A country with states or provinces under it (the United States, Canada) gathers its
    // opportunities from every one of them, after anything recorded at the country level itself.
    const kids = !local.length ? [] : Object.values(recs).filter(p => p.type === "place" && p.parent === local[0]).map(p => p.id).sort(cmp);
    const scope = local.concat(kids);
    const at = o => Math.min(scope.indexOf(o.place), local.length);
    // Psychedelic organizations, plus any other organization that supplies experience one of this route's steps needs.
    // Organizations based elsewhere that take people from this place (an international network, a remote
    // volunteer program) come after the local ones, and only when they fit the role or offer what a step needs.
    const servesHere = o => !scope.includes(o.place) && (o.serves || []).some(x => ch.includes(x));
    const orgs = Object.values(recs).filter(o => o.type === "organization" && (scope.includes(o.place) || servesHere(o))
      && (o.psychedelic || offersWanted(o)) && !(servesHere(o) && tier(o) > 3));
    const at2 = o => servesHere(o) ? local.length + 1 : at(o);
    orgs.sort((a, b) => cmpTuple([at2(a), tier(a), lower(a.name)], [at2(b), tier(b), lower(b.name)]));
    const all = orgs.map(o => line(recs, kb, today, o, {
      kind: o.kind ?? null, url: o.url ?? null, tier: tier(o), placeOf: o.place,
      fits: (o.relatedTo || []).filter(x => has(recs, x) && x.startsWith("role:")).map(x => recs[x].name), does: o.role ?? null,
      offers: (o.offers || []).slice().sort(cmp), careers: o.careers ?? null, fromElsewhere: servesHere(o),
    }));
    for (const o of all) {
      if (o.tier > 3) continue;
      // An organization that offers the project type a step needs goes on every such step.
      const offered = steps.filter(s => s.status !== "done" && (s.projectTypes || []).some(x => o.offers.includes(x)));
      if (offered.length) { for (const s of offered) s.opportunities.push(o.record); continue; }
      const kinds = OPP_STEP_KINDS[o.kind] || [];
      for (const s of steps) if (kinds.includes(s.kind) && s.status !== "done") { s.opportunities.push(o.record); break; }
    }
    const lead = all.filter(o => o.tier <= 3);
    return { show: lead.slice(0, SHOW_FIRST), more: lead.slice(SHOW_FIRST), elsewhereInPlace: all.filter(o => o.tier === 4), all };
  }

  function breakdown(kb, role, place, degrees = [], holdsIn = [], todayIn = null) {
    const recs = kb.records;
    const today = todayIn ? new Date(todayIn + "T00:00:00Z") : new Date(new Date().toISOString().slice(0, 10) + "T00:00:00Z");
    const roleId = role.startsWith("role:") ? role : "role:world:" + role;
    let placeId = place.startsWith("place:") ? place : "place:" + place;
    if (!has(recs, roleId)) throw new Error("no role " + roleId);
    const R = recs[roleId]; const holds = new Set(holdsIn); const notes = [];
    const asked = placeId;
    if (!has(recs, placeId)) {
      const parent = parentOfUnbuilt(recs, placeId);
      notes.push({ kind: "unbuilt", text: `${unbuiltName(placeId)} hasn't been added yet. Only the steps and opportunities for ${recs[parent].name} are shown.`, record: parent });
      placeId = parent;
    }
    const ch = chain(recs, placeId);
    const creds = new Set(R.credentials || []); const cands = [], hidden = [];
    for (const r of Object.values(recs)) {
      if (r.type !== "route" || !ch.includes(r.place)) continue;
      if (r.role !== roleId && !creds.has(r.credential)) continue;
      const need = (r.from || []).filter(x => !holds.has(x));
      if (need.length) { hidden.push({ record: r.id, why: "needs " + [...new Set(need)].sort().join(", ") }); continue; }
      if (r.kind === "grandfather" && expired(recs, r)) { hidden.push({ record: r.id, why: "grandfather window closed" }); continue; }
      cands.push(r);
    }
    if (!cands.length) notes.push({ kind: "no_route", text: `No route to ${R.name} is recorded for this place yet.` });
    const rank = r => [KIND_ORDER.includes(r.kind) ? KIND_ORDER.indexOf(r.kind) : 99, -depth(ch, r.place), r.id];
    const byRank = arr => [...arr].sort((a, b) => cmpTuple(rank(a), rank(b)));
    const typ = cands.filter(r => r.kind === "typical").sort((a, b) => cmpTuple([-depth(ch, a.place), a.id], [-depth(ch, b.place), b.id]));
    const base = typ.length ? typ[0] : (cands.length ? byRank(cands)[0] : null);
    let local = [];
    if (base) {
      const deeper = cands.filter(r => r !== base && r.kind === "original" && depth(ch, r.place) > depth(ch, base.place) && r.role === roleId);
      if (deeper.length) {
        const dmax = Math.max(...deeper.map(r => depth(ch, r.place)));
        local = deeper.filter(r => depth(ch, r.place) === dmax).sort((a, b) => cmp(a.id, b.id));
      } else if ((R.licenseVia || []).length) {
        // Builds on another role's license: that role's local license routes stand in (see engine.py).
        const via = R.licenseVia;
        const vr = Object.values(recs).filter(r => r.type === "route" && via.includes(r.role) && r.kind === "original"
          && ch.includes(r.place) && depth(ch, r.place) > depth(ch, base.place) && !(r.from || []).some(x => !holds.has(x)));
        if (vr.length) {
          const dmax = Math.max(...vr.map(r => depth(ch, r.place)));
          local = vr.filter(r => depth(ch, r.place) === dmax).sort((a, b) => (via.indexOf(a.role) - via.indexOf(b.role)) || cmp(a.id, b.id));
        }
      }
    }
    const mainRoutes = base ? [base] : [];
    let steps = [];
    const droppedRefs = new Set();
    if (base) {
      steps = base.steps.map(s => Object.assign({}, s, { route: base.id }));
      if (local.length) {
        const loc = local[0]; mainRoutes.push(loc);
        const kindOf = id => (recs[id] || {}).kind;
        const lic = steps.filter(s => kindOf(s.requirement) === "holds_credential" && !((recs[s.requirement].refs || []).length || (recs[s.requirement].anyOf || []).length));
        const have = new Set(steps.map(s => s.requirement));
        const locReqs = new Set(loc.steps.map(x => x.requirement));
        const locKinds = new Set(loc.steps.map(s => kindOf(s.requirement)).filter(k => REPLACED_KINDS.has(k)));
        // The place's own degree replaces general degree steps at its level or above; its own licensing
        // exam replaces general exams (a jurisprudence or ethics test alone does not). See engine.py.
        const lvl = q => q.tuitionLevel.map(l => LEVEL_RANK[l]);
        const locDeg = loc.steps.map(s => recs[s.requirement] || {}).filter(q => q.kind === "degree" && (q.tuitionLevel || []).length);
        const locMin = locDeg.length ? Math.min(...locDeg.map(q => Math.min(...lvl(q)))) : null;
        const locExam = loc.steps.some(s => kindOf(s.requirement) === "exam" && LICENSING_EXAM.test(recs[s.requirement].name || ""));
        const replaced = s => {
          const q = recs[s.requirement] || {}, k = q.kind;
          if (locReqs.has(s.requirement)) return false;
          if (locKinds.has(k)) return true;
          if (k === "degree" && locMin !== null && (q.tuitionLevel || []).length) return Math.max(...lvl(q)) >= locMin;
          return k === "exam" && locExam;
        };
        for (const s of steps) if (replaced(s)) ((recs[s.requirement] || {}).refs || []).forEach(x => droppedRefs.add(x));
        steps = steps.filter(s => !replaced(s));
        const add = loc.steps.filter(s => !have.has(s.requirement)).map(s => Object.assign({}, s, { route: loc.id }));
        if (lic.length && steps.includes(lic[0])) {
          const at = lic[0].order;
          const span = add.length ? Math.max(...add.map(s => s.order)) - Math.min(...add.map(s => s.order)) + 1 : 0;
          const lo = add.length ? Math.min(...add.map(s => s.order)) : 0;
          const nw = steps.filter(s => s !== lic[0]);
          for (const s of nw) if (s.order > at) s.order += span - 1;
          for (const s of add) s.order = at + s.order - lo;
          steps = nw.concat(add);
        } else if (lic.length) {
          // the general license step was itself replaced; mirror Python, which still splices at its order
          const at = lic[0].order;
          const span = add.length ? Math.max(...add.map(s => s.order)) - Math.min(...add.map(s => s.order)) + 1 : 0;
          const lo = add.length ? Math.min(...add.map(s => s.order)) : 0;
          const nw = steps.filter(s => s !== lic[0]);
          for (const s of nw) if (s.order > at) s.order += span - 1;
          for (const s of add) s.order = at + s.order - lo;
          steps = nw.concat(add);
        } else {
          steps = loc.steps.map(s => Object.assign({}, s, { route: loc.id }));
        }
      }
      steps.sort((a, b) => cmpTuple([a.order, a.requirement], [b.order, b.requirement]));
    }
    const earned = mainRoutes.filter(r => r.credential).map(r => r.credential);
    const already = earned.filter(c => holds.has(c));
    const outSteps = [];
    for (const s of steps) {
      const q = recs[s.requirement]; if (!q) continue;
      const [st, why] = status(q, degrees, holds);
      outSteps.push(line(recs, kb, today, q, {
        order: s.order, optional: !!s.optional, kind: q.kind ?? null, summary: q.summary ?? null, status: st, statusNote: why,
        route: s.route, conditions: studentNote(q.conditions), time: time(q, ch), questions: [], opportunities: [], changes: [],
        projectTypes: projectTypesFor(recs, q.id),
      }));
    }
    const routeIds = new Set(mainRoutes.map(r => r.id));
    for (const qn of Object.values(recs)) {
      if (qn.type !== "question" || qn.status !== "open") continue;
      const ab = new Set(qn.about || []);
      for (const st of outSteps) if (ab.has(st.record))
        st.questions.push(line(recs, kb, today, qn, { askOf: qn.askOf ?? null, askOfName: (recs[qn.askOf || ""] || {}).name ?? null }));
    }
    const pending = Object.values(recs).filter(r => r.type === "rule" && ["proposed", "adopted_pending"].includes(r.status) && ch.includes(r.place));
    for (const rule of pending) {
      const gov = new Set(rule.governs || []);
      for (const st of outSteps) if (gov.has(st.record) || gov.has(st.route))
        st.changes.push(line(recs, kb, today, rule, { status: rule.status ?? null, effective: rule.effective ?? null }));
    }
    const waivers = cands.filter(r => WAIVER_KINDS.has(r.kind)).map(r => line(recs, kb, today, r, { kind: r.kind ?? null, summary: r.summary ?? null }));
    const feeOut = fees(recs, kb, today, mainRoutes, outSteps, new Set([...holds, ...droppedRefs]));
    const timeOut = totalTime(outSteps);
    const schoolOut = school(recs, kb, today, outSteps, ch);
    const opps = opportunities(recs, kb, today, R, ch, outSteps);
    const researched = new Set((kb.oppsChecked || {}).places || []);
    const localPlaces = ch.filter(p => p !== "place:world" && p !== "place:eu");
    const basedHere = opps.all.filter(o => !o.fromElsewhere);
    if (localPlaces.length && basedHere.some(o => !localPlaces.includes(o.placeOf)))
      notes.push({ kind: "opportunities_by_state", text: `These opportunities are spread across ${recs[localPlaces[0]].name}. Choose a state, province or territory to see the ones closest to you.`, record: localPlaces[0] });
    if (!basedHere.length) {
      if (localPlaces.length && researched.has(seg(localPlaces[0])))
        notes.push({ kind: "no_opportunities", text: `We found no psychedelic research centers, courses, trials or government programs based in ${recs[localPlaces[0]].name} as of ${(kb.oppsChecked || {}).asOf}. The steps above still apply, and national trials sometimes add local sites.`, record: localPlaces[0] });
      else if (localPlaces.length)
        notes.push({ kind: "opportunities_pending", text: `Opportunities for ${recs[localPlaces[0]].name} haven't been researched yet.`, record: localPlaces[0] });
    }
    const law = [];
    for (const p of ch) { const b = recs[`rule:${seg(p)}:baseline-legal-status`]; if (b) { law.push(line(recs, kb, today, b, { summary: b.summary ?? null, status: b.status ?? null })); break; } }
    const earnedSet = new Set(earned);
    const govRules = Object.values(recs).filter(r => r.type === "rule" && ch.includes(r.place)
      && (r.governs || []).some(g => routeIds.has(g) || earnedSet.has(g)) && !pending.includes(r)).sort((a, b) => cmp(a.id, b.id));
    for (const r of govRules) law.push(line(recs, kb, today, r, { summary: r.summary ?? null, status: r.status ?? null }));
    if (R.licensed && !local.length && !cands.some(r => r.credential))
      notes.push({ kind: "no_license_here", text: `${R.name} needs a license in some places, but no license for it is recorded in ${recs[placeId].name}.`, record: placeId });
    let others = byRank(cands).filter(r => !mainRoutes.includes(r) && !WAIVER_KINDS.has(r.kind));
    others = others.concat(local.slice(1).filter(r => !others.includes(r)));
    const otherLines = others.slice(0, OTHER_ROUTES).map(r => line(recs, kb, today, r, { kind: r.kind ?? null, summary: r.summary ?? null, credential: r.credential ?? null, steps: r.steps.length }));
    const projectTypeLines = {};
    for (const st of outSteps) for (const pt of st.projectTypes || []) if (!(pt in projectTypeLines)) {
      const r = recs[pt];
      projectTypeLines[pt] = line(recs, kb, today, r, { does: r.does ?? null, deliverable: r.deliverable ?? null, supplies: r.supplies ?? null,
        hosts: r.hosts ?? null, hoursPerWeek: r.hoursPerWeek ?? null, months: r.months ?? null });
    }
    const timeSources = {};
    for (const st of outSteps) for (const i of st.time.sources || []) if (has(recs, i)) timeSources[i] = { id: i, name: recs[i].name ?? null, url: recs[i].url ?? null, tier: recs[i].tier ?? null };
    return {
      asked: { role: roleId, place: asked, degrees: degrees.map(d => [...d]), holds: [...holds].sort() },
      role: line(recs, kb, today, R, { summary: R.summary ?? null, field: R.field ?? null }),
      place: line(recs, kb, today, recs[placeId]),
      chain: ch, opportunities: opps, law,
      routes: mainRoutes.map(r => line(recs, kb, today, r, { kind: r.kind ?? null, credential: r.credential ?? null })),
      alreadyHeld: already, steps: outSteps, totals: { time: timeOut, fees: feeOut, school: schoolOut }, waivers, otherRoutes: otherLines,
      hiddenRoutes: hidden, notes, projectTypes: projectTypeLines, dataAsOf: kb.dataAsOf, timeSources,
      ...support(recs, kb, today, R, ch, outSteps),
    };
  }
  const FUNDING_ORDER = ["grant", "scholarship", "fellowship", "stipend", "traineeship_grant", "loan_repayment", "loan_forgiveness", "discount", "loan", "finder"];
  const PROGRAM_ORDER = ["mentorship", "seminar", "clinical_learning", "training_access", "opportunity_matching", "fellowship"];
  const STATUS_ORDER = ["live", "pilot", "planned"];
  const SUPPORT_INDEX = new WeakMap();
  const PRACTICE_ORDER = ["scope", "liability", "business", "insurance", "records", "telehealth", "advertising"];
  function forRole(rec, R) {
    const roles = rec.roles || [], fields = rec.fields || [];
    if (!roles.length && !fields.length) return true;
    return roles.includes(R.id) || fields.includes(R.field) || (R.alsoIn || []).some(f => fields.includes(f));
  }
  function support(recs, kb, today, R, ch, steps) {
    const openSteps = steps.filter(s => s.status !== "done");
    const orders = rec => {
      const levels = rec.levels || [], kinds = rec.stepKinds || [], pts = rec.projectTypes || [];
      if (!levels.length && !kinds.length && !pts.length) return null;
      const out = [];
      for (const s of openSteps) {
        const q = recs[s.record];
        if ((levels.length && q.kind === "degree" && (q.tuitionLevel || []).some(l => levels.includes(l)))
          || (kinds.length && kinds.includes(q.kind)) || (pts.length && (s.projectTypes || []).some(p => pts.includes(p)))) out.push(s.order);
      }
      return out;
    };
    const funding = [], programs = [], practice = [], signals = [];
    if (!SUPPORT_INDEX.has(recs)) SUPPORT_INDEX.set(recs, Object.values(recs).filter(r => ["funding", "program", "practice", "signal"].includes(r.type)).sort((a, b) => cmp(a.id, b.id)));
    for (const r of SUPPORT_INDEX.get(recs)) {
      const t = r.type;
      if (!["funding", "program", "practice", "signal"].includes(t) || r.held || !forRole(r, R)) continue;
      if (t === "signal") { signals.push(line(recs, kb, today, r, { summary: r.summary ?? null, date: r.date ?? null })); continue; }
      if (!ch.includes(r.place)) continue;
      if (t === "practice") {
        const lic = r.licensed;
        if (lic !== undefined && lic !== null && Boolean(R.licensed) !== lic) continue;
        practice.push(line(recs, kb, today, r, { topic: r.topic ?? null, summary: r.summary ?? null }));
        continue;
      }
      const o = orders(r);
      if (o !== null && !o.length) continue;
      if (t === "funding") funding.push(line(recs, kb, today, r, { kind: r.kind ?? null, provider: r.provider ?? null, url: r.url ?? null,
        covers: r.covers ?? null, eligibility: r.eligibility ?? null, amount: r.amount ?? null, steps: o || [] }));
      else programs.push(line(recs, kb, today, r, { kind: r.kind ?? null, status: r.status ?? null, url: r.url ?? null, does: r.does ?? null, steps: o || [] }));
    }
    funding.sort((a, b) => cmpTuple([FUNDING_ORDER.indexOf(a.kind), a.name], [FUNDING_ORDER.indexOf(b.kind), b.name]));
    programs.sort((a, b) => cmpTuple([STATUS_ORDER.indexOf(a.status), PROGRAM_ORDER.indexOf(a.kind), a.name], [STATUS_ORDER.indexOf(b.status), PROGRAM_ORDER.indexOf(b.kind), b.name]));
    practice.sort((a, b) => cmpTuple([PRACTICE_ORDER.indexOf(a.topic), a.name], [PRACTICE_ORDER.indexOf(b.topic), b.name]));
    signals.sort((a, b) => cmp(b.date || "", a.date || "") || cmp(a.name, b.name));
    const ol = R.outlook || {}, g = ol.growth;
    const growth = g ? { code: g.code, title: g.title, percent: g.percent, years: g.years, sources: cite(recs, g) } : null;
    return { funding, ipn: programs, practice, outlook: { psychedelicWork: ol.psychedelicWork ?? null, why: ol.why ?? null, growth, signals } };
  }
  function money(cur, lo, hi) {
    const sym = { USD: "$", CAD: "CA$", AUD: "A$", GBP: "£", EUR: "€" }[cur] ?? (cur + " ");
    const f = v => sym + (Number.isInteger(v) ? v.toLocaleString("en-US") : v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
    return lo === hi ? f(lo) : `${f(lo)} to ${f(hi)}`;
  }
  return { breakdown, about, money, chain, DEGREE_LEVELS };
})();
if (typeof module !== "undefined") module.exports = PathEngine;
