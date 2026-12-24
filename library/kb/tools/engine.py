#!/usr/bin/env python3
"""Pathway engine: turns a student's answers into a route, following the rules in
"Find Your Pathway: how the engine builds a route" (Claude Doc, signed off 2026-12-08).

The engine adds no facts. Every line it returns names the record it came from, and every
record names its sources.

  python3 library/kb/tools/engine.py --role psilocybin-facilitator --place us-or
  python3 library/kb/tools/engine.py --role mental-health-counselor --place us-co \
      --degree bachelors:psychology --holds credential:us:example --format md

Standard library only.
"""
import argparse
import datetime as dt
import glob
import json
import os
import math
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.dirname(HERE)

KIND_ORDER = ["typical", "original", "alternative", "career_change", "provisional", "military",
              "waiver", "grandfather", "endorsement", "reciprocity", "upgrade"]
SHORTCUT_KINDS = {"endorsement", "reciprocity", "upgrade", "career_change"}
WAIVER_KINDS = {"waiver", "military", "provisional"}
ONE_TIME_STAGES = {"application", "exam", "training", "initial_license"}
ONGOING_STAGES = {"renewal"}
ZERO_TIME_KINDS = {"exam", "application", "background_check", "age", "first_aid"}
ONGOING_KINDS = {"continuing_education"}
ALONGSIDE_KINDS = {"skill", "other", "affiliation"}  # built up during the other steps, not a stretch of time of its own
DEGREE_LEVELS = {"high_school": 1, "associate": 2, "bachelors": 3, "masters": 4, "doctorate": 5}
DEGREE_WORDS = [  # checked in order: the highest level named in a requirement wins
    ("doctorate", r"\b(doctor|doctoral|doctorate|ph\.?d|psy\.?d|m\.?d\.?|juris doctor|j\.?d\.?|medical degree|law degree|pharm\.?d|pharmacy degree|research degree)\b"),
    ("masters", r"\bmaster"),
    ("bachelors", r"\bbachelor|\bundergraduate degree|\bfirst degree|\bhonours degree"),
    ("associate", r"\bassociate degree|\bassociate's"),
    ("high_school", r"\bhigh school|\bsecondary school|\bdiploma or equivalent|\bged\b"),
]
STOP = {"a", "an", "the", "in", "of", "or", "and", "related", "field", "degree", "any", "with", "for", "to", "from",
        "accredited", "approved", "program", "programme", "science", "sciences", "studies", "equivalent"}
OPP_STEP_KINDS = {
    "school": {"degree", "coursework", "training_program"},
    "training_program": {"training_program", "coursework", "practicum", "continuing_education"},
    "accreditor": {"degree", "coursework", "training_program"},
    "research": {"research_experience", "position", "experience_hours", "fellowship", "publication"},
    "research_center": {"research_experience", "position", "experience_hours", "fellowship", "publication"},
    "employer": {"position", "experience_hours", "supervised_hours", "practicum", "volunteer"},
    "clinic": {"position", "experience_hours", "supervised_hours", "practicum", "research_experience"},
    "company": {"position", "experience_hours"},
    "funder": {"fellowship", "research_experience"},
}
REPLACED_KINDS = {"supervised_hours", "experience_hours", "practicum", "supervision"}
LEVEL_RANK = {"secondary": 0, "associate": 1, "bachelors": 2, "graduate": 3, "professional": 4, "medicine": 4}
# A place's exam replaces general exams only when it is itself a licensing exam (not a jurisprudence,
# law-and-ethics or oral test alone).
LICENSING_EXAM = re.compile(r"national|clinical|ic&rc|\bnce\b|ncmhce|eppp|aswb|naplex|written|licens|certification exam|state (psychotherapy |licensing )?exam|naadac|\bcap exam|addictions therapist exam", re.I)
SHOW_FIRST = 5
OTHER_ROUTES = 2


# ---------------------------------------------------------------- loading

def load(records_dir=None, tools_dir=None):
    """Load every record into {id: record}, plus the recheck cycles and researched places."""
    records_dir = records_dir or os.path.join(KB, "records")
    tools_dir = tools_dir or HERE
    recs = {}
    for f in sorted(glob.glob(os.path.join(records_dir, "**", "*.json"), recursive=True)):
        with open(f, encoding="utf-8") as fh:
            data = json.load(fh)
        for r in (data if isinstance(data, list) else [data]):
            recs[r["id"]] = r
    recheck = _json(os.path.join(os.path.dirname(records_dir), "recheck.json"), {"days": {}})
    checked = _json(os.path.join(tools_dir, "opportunities-checked.json"), {"places": [], "asOf": None})
    return {"records": recs, "recheck": recheck, "oppsChecked": checked}


def _json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except OSError:
        return default


# ---------------------------------------------------------------- helpers

def seg(place_id):
    return place_id.split(":", 1)[1]


def chain(recs, place_id):
    """Deepest place first, up to world; an EU member also reads the EU layer."""
    out, cur = [], place_id
    while cur and cur in recs:
        out.append(cur)
        cur = recs[cur].get("parent")
    if "place:world" not in out and "place:world" in recs:
        out.append("place:world")
    eu = recs.get("place:eu")
    if eu and any(p in (eu.get("members") or []) for p in out):
        out.insert(len(out) - 1, "place:eu")
    return out


def depth(ch, place_id):
    return len(ch) - ch.index(place_id) if place_id in ch else -1


def stale(rec, kb, today):
    """True when the record is past its recheck date."""
    if not rec.get("checked"):
        return False
    days = rec.get("recheckDays")
    if days is None:
        cyc = kb["recheck"].get("days", {})
        days = cyc.get("psychedelic") if rec.get("psychedelic") else cyc.get(rec.get("type"))
    if not days:
        return False
    return dt.date.fromisoformat(rec["checked"]) + dt.timedelta(days=days) < today


def cite(recs, rec):
    """The record's sources as {id, name, url, tier}."""
    out = []
    for c in rec.get("sources") or []:
        s = recs.get(c.get("source"))
        if s:
            out.append({"id": s["id"], "name": s.get("name"), "url": s.get("url"), "tier": s.get("tier"),
                        "locator": c.get("locator")})
    return out


def line(recs, kb, today, rec, **extra):
    """One output line: always tied to a record and its sources."""
    d = {"record": rec["id"], "name": rec.get("name"), "sources": cite(recs, rec),
         "checked": rec.get("checked"), "stale": stale(rec, kb, today)}
    d["secondary"] = any(s["tier"] == "secondary" for s in d["sources"])
    d.update(extra)
    return d


def degree_level(text):
    t = text.lower()
    for level, pat in DEGREE_WORDS:
        if re.search(pat, t):
            return level
    return None


def lowest_degree_level(text):
    """The entry level a summary names ("A bachelor's for entry roles; a master's for...") -> 'bachelors'."""
    t = text.lower()
    found = [lvl for lvl, pat in DEGREE_WORDS if re.search(pat, t)]
    return min(found, key=lambda l: DEGREE_LEVELS[l]) if found else None


def field_words(text):
    t = text.lower()
    m = re.search(r"\b(?:in|of)\s+(.+)$", t)
    if not m:
        return set()
    return {w for w in re.findall(r"[a-z]+", m.group(1)) if w not in STOP and len(w) > 2}


# ---------------------------------------------------------------- the engine

def breakdown(kb, role, place, degrees=(), holds=(), today=None):
    """Build the breakdown for a role in a place.

    degrees: list of (level, field) with level in DEGREE_LEVELS; field may be ''.
    holds:   credential ids the student already holds.
    """
    recs = kb["records"]
    today = dt.date.fromisoformat(today) if isinstance(today, str) else (today or dt.date.today())
    role_id = role if role.startswith("role:") else f"role:world:{role}"
    place_id = place if place.startswith("place:") else f"place:{place}"
    if role_id not in recs:
        raise KeyError(f"no role {role_id}")
    R = recs[role_id]
    holds = set(holds)
    notes = []

    # Place not built: fall back to its nearest built parent, and say so (Gaps).
    asked = place_id
    if place_id not in recs:
        parent = _parent_of_unbuilt(recs, place_id)
        notes.append({"kind": "unbuilt", "text": f"{_unbuilt_name(place_id)} hasn't been added yet. "
                      f"Only the steps and opportunities for {recs[parent]['name']} are shown.", "record": parent})
        place_id = parent
    ch = chain(recs, place_id)

    # 1-3. Collect usable routes along the chain.
    creds = set(R.get("credentials") or [])
    cands, hidden = [], []
    for r in recs.values():
        if r.get("type") != "route" or r.get("place") not in ch:
            continue
        if r.get("role") != role_id and r.get("credential") not in creds:
            continue
        need = set(r.get("from") or [])
        if need - holds:
            hidden.append({"record": r["id"], "why": "needs " + ", ".join(sorted(need - holds))})
            continue
        if r.get("kind") == "grandfather" and _expired(recs, r):
            hidden.append({"record": r["id"], "why": "grandfather window closed"})
            continue
        cands.append(r)
    if not cands:
        notes.append({"kind": "no_route", "text": f"No route to {R['name']} is recorded for this place yet."})

    def rank(r):
        k = r.get("kind")
        return (KIND_ORDER.index(k) if k in KIND_ORDER else 99, -depth(ch, r["place"]), r["id"])

    # 4. Base route: deepest typical route; a deeper place's own license route replaces the
    # general license step (or the whole base when the base has no license step).
    typical = sorted([r for r in cands if r.get("kind") == "typical"], key=lambda r: (-depth(ch, r["place"]), r["id"]))
    base = typical[0] if typical else (sorted(cands, key=rank)[0] if cands else None)
    local = []
    if base:
        deeper = [r for r in cands if r is not base and r.get("kind") == "original"
                  and depth(ch, r["place"]) > depth(ch, base["place"]) and r.get("role") == role_id]
        if deeper:
            dmax = max(depth(ch, r["place"]) for r in deeper)
            local = sorted([r for r in deeper if depth(ch, r["place"]) == dmax], key=lambda r: r["id"])
        elif R.get("licenseVia"):
            # No license route of its own here: the role builds on another role's license, so that
            # role's local license routes stand in (in the order the role lists them; the rest are
            # shown under "Other ways in").
            via = R["licenseVia"]
            vr = [r for r in recs.values() if r.get("type") == "route" and r.get("role") in via
                  and r.get("kind") == "original" and r.get("place") in ch and depth(ch, r["place"]) > depth(ch, base["place"])
                  and not (set(r.get("from") or []) - holds)]
            if vr:
                dmax = max(depth(ch, r["place"]) for r in vr)
                local = sorted([r for r in vr if depth(ch, r["place"]) == dmax], key=lambda r: (via.index(r["role"]), r["id"]))
    main_routes = [base] if base else []
    steps = []
    dropped_refs = set()
    if base:
        steps = [dict(s, route=base["id"]) for s in base["steps"]]
        if local:
            loc = local[0]
            main_routes.append(loc)
            lic = [s for s in steps if recs.get(s["requirement"], {}).get("kind") == "holds_credential"
                   and not (recs[s["requirement"]].get("refs") or recs[s["requirement"]].get("anyOf"))]
            have = {s["requirement"] for s in steps}
            # The place's own hours or practice requirement replaces the general one.
            loc_kinds = {recs.get(s["requirement"], {}).get("kind") for s in loc["steps"]} & REPLACED_KINDS
            loc_reqs = {x["requirement"] for x in loc["steps"]}
            # The place's own degree replaces general degree steps at its level or above; its own
            # licensing exam replaces general exams (a jurisprudence or ethics test alone does not).
            # (Only degree steps with a recorded level take part.)
            loc_deg = [recs[x["requirement"]] for x in loc["steps"] if recs.get(x["requirement"], {}).get("kind") == "degree"
                       and recs[x["requirement"]].get("tuitionLevel")]
            loc_min = min((min(LEVEL_RANK[l] for l in q["tuitionLevel"]) for q in loc_deg), default=None)
            loc_exam = any(recs.get(x["requirement"], {}).get("kind") == "exam"
                           and LICENSING_EXAM.search(recs[x["requirement"]].get("name", "")) for x in loc["steps"])

            def replaced(s):
                q = recs.get(s["requirement"], {})
                k = q.get("kind")
                if s["requirement"] in loc_reqs:
                    return False
                if k in loc_kinds:
                    return True
                if k == "degree" and loc_min is not None and q.get("tuitionLevel"):
                    return max(LEVEL_RANK[l] for l in q["tuitionLevel"]) >= loc_min
                return k == "exam" and loc_exam
            for s in steps:
                if replaced(s):
                    dropped_refs.update(recs.get(s["requirement"], {}).get("refs") or [])
            steps = [s for s in steps if not replaced(s)]
            add = [dict(s, route=loc["id"]) for s in loc["steps"] if s["requirement"] not in have]
            if lic:
                at = lic[0]["order"]
                span = max(s["order"] for s in add) - min(s["order"] for s in add) + 1 if add else 0
                lo = min((s["order"] for s in add), default=0)
                new = [s for s in steps if s is not lic[0]]
                for s in new:
                    if s["order"] > at:
                        s["order"] += span - 1
                for s in add:
                    s["order"] = at + s["order"] - lo
                steps = new + add
            else:
                steps = [dict(s, route=loc["id"]) for s in loc["steps"]]
        steps.sort(key=lambda s: (s["order"], s["requirement"]))

    # Already hold what the main route earns?
    earned = [r.get("credential") for r in main_routes if r.get("credential")]
    already = [c for c in earned if c in holds]

    # 5 + Skipping steps.
    out_steps = []
    for s in steps:
        q = recs.get(s["requirement"])
        if not q:
            continue
        status, why = _status(q, degrees, holds)
        out_steps.append(line(recs, kb, today, q, order=s["order"], optional=bool(s.get("optional")),
                              kind=q.get("kind"), summary=q.get("summary"), status=status, statusNote=why,
                              route=s["route"], conditions=_student_note(q.get("conditions")),
                              time=_time(q, ch), questions=[], opportunities=[], changes=[],
                              projectTypes=_project_types(recs, q["id"])))

    # Open questions and coming changes on each step.
    route_ids = {r["id"] for r in main_routes}
    for qn in recs.values():
        if qn.get("type") != "question" or qn.get("status") != "open":
            continue
        about = set(qn.get("about") or [])
        for st in out_steps:
            if st["record"] in about:
                st["questions"].append(line(recs, kb, today, qn, askOf=qn.get("askOf"), askOfName=(recs.get(qn.get("askOf") or "") or {}).get("name")))
    pending = [r for r in recs.values() if r.get("type") == "rule" and r.get("status") in ("proposed", "adopted_pending")
               and r.get("place") in ch]
    for rule in pending:
        gov = set(rule.get("governs") or [])
        for st in out_steps:
            if st["record"] in gov or st["route"] in gov:
                st["changes"].append(line(recs, kb, today, rule, status=rule.get("status"), effective=rule.get("effective")))

    # Waivers: shown, never applied.
    waivers = [line(recs, kb, today, r, kind=r.get("kind"), summary=r.get("summary"))
               for r in cands if r.get("kind") in WAIVER_KINDS]

    # Fees and time.
    fees = _fees(recs, kb, today, main_routes, out_steps, holds | dropped_refs, ch)
    time = _total_time(out_steps)
    school = _school(recs, kb, today, out_steps, ch)

    # Opportunities.
    opps = _opportunities(recs, kb, today, R, ch, out_steps)
    researched = set(kb["oppsChecked"].get("places") or [])
    local_places = [p for p in ch if p not in ("place:world", "place:eu")]
    based_here = [o for o in opps["all"] if not o["fromElsewhere"]]
    if local_places and any(o["placeOf"] != local_places[0] and o["placeOf"] not in local_places for o in based_here):
        notes.append({"kind": "opportunities_by_state", "text": (
            f"These opportunities are spread across {recs[local_places[0]]['name']}. Choose a state, province or "
            f"territory to see the ones closest to you."), "record": local_places[0]})
    if not based_here:
        if seg(local_places[0]) in researched if local_places else False:
            notes.append({"kind": "no_opportunities", "text": (
                f"We found no psychedelic research centers, courses, trials or government programs based in "
                f"{recs[local_places[0]]['name']} as of {kb['oppsChecked'].get('asOf')}. The steps above still apply, "
                f"and national trials sometimes add local sites."), "record": local_places[0]})
        elif local_places:
            notes.append({"kind": "opportunities_pending", "text": (
                f"Opportunities for {recs[local_places[0]]['name']} haven't been researched yet."), "record": local_places[0]})

    # Law first, once.
    law = []
    for p in ch:
        b = recs.get(f"rule:{seg(p)}:baseline-legal-status")
        if b:
            law.append(line(recs, kb, today, b, summary=b.get("summary"), status=b.get("status")))
            break
    gov_rules = [r for r in recs.values() if r.get("type") == "rule" and r.get("place") in ch
                 and set(r.get("governs") or []) & (route_ids | set(earned)) and r not in pending]
    for r in sorted(gov_rules, key=lambda r: r["id"]):
        law.append(line(recs, kb, today, r, summary=r.get("summary"), status=r.get("status")))
    if R.get("licensed") and not local and not any(r.get("credential") for r in cands):
        notes.append({"kind": "no_license_here", "text": (
            f"{R['name']} needs a license in some places, but no license for it is recorded in "
            f"{recs[place_id]['name']}."), "record": place_id})

    # Other ways in.
    others = [r for r in sorted(cands, key=rank) if r not in main_routes and r.get("kind") not in WAIVER_KINDS]
    others += [r for r in local[1:] if r not in others]
    other_lines = [line(recs, kb, today, r, kind=r.get("kind"), summary=r.get("summary"),
                        credential=r.get("credential"), steps=len(r["steps"]))
                   for r in others[:OTHER_ROUTES]]

    return {
        "asked": {"role": role_id, "place": asked, "degrees": [list(d) for d in degrees], "holds": sorted(holds)},
        "role": line(recs, kb, today, R, summary=R.get("summary"), field=R.get("field")),
        "place": line(recs, kb, today, recs[place_id]),
        "chain": ch,
        "opportunities": opps,
        "law": law,
        "routes": [line(recs, kb, today, r, kind=r.get("kind"), credential=r.get("credential")) for r in main_routes],
        "alreadyHeld": already,
        "steps": out_steps,
        "totals": {"time": time, "fees": fees, "school": school},
        "waivers": waivers,
        "otherRoutes": other_lines,
        "hiddenRoutes": hidden,
        "notes": notes,
        "projectTypes": {pt: line(recs, kb, today, recs[pt], does=recs[pt].get("does"), deliverable=recs[pt].get("deliverable"),
                                  supplies=recs[pt].get("supplies"), hosts=recs[pt].get("hosts"),
                                  hoursPerWeek=recs[pt].get("hoursPerWeek"), months=recs[pt].get("months"))
                         for st in out_steps for pt in st.get("projectTypes") or []},
        "dataAsOf": max((r.get("checked") or "") for r in recs.values()),
        "timeSources": {i: {"id": i, "name": recs[i].get("name"), "url": recs[i].get("url"), "tier": recs[i].get("tier")}
                        for st in out_steps for i in st["time"].get("sources") or [] if i in recs},
        **_support(recs, kb, today, R, ch, out_steps),
    }


def _student_note(text):
    """Drop the sentences that describe the data model ("the place layer adds...") rather than the step."""
    if not text:
        return None
    keep = [x for x in re.split(r"(?<=[.])\s+", text) if "place layer" not in x]
    return " ".join(keep).strip() or None


def _parent_of_unbuilt(recs, place_id):
    s = seg(place_id)
    while "-" in s:
        s = s.rsplit("-", 1)[0]
        if f"place:{s}" in recs:
            return f"place:{s}"
    return "place:world"


UNBUILT_NAMES = {"ca-sk": "Saskatchewan", "ca-nl": "Newfoundland and Labrador", "ca-nt": "Northwest Territories",
                 "ca-nu": "Nunavut", "ca-yt": "Yukon"}


def _unbuilt_name(place_id):
    return UNBUILT_NAMES.get(seg(place_id), seg(place_id).upper())


def _expired(recs, route):
    for r in recs.values():
        if r.get("type") == "rule" and route["id"] in (r.get("governs") or []) and r.get("status") in ("expired", "repealed", "struck_down"):
            return True
    return False


def _status(q, degrees, holds):
    """'done', 'open' or 'check' (looks met but needs the issuer to confirm; stays open)."""
    kind = q.get("kind")
    text = " ".join(filter(None, [q.get("name"), q.get("summary")]))
    if kind == "degree":
        need = degree_level(q.get("name") or "") or lowest_degree_level(q.get("summary") or "")
        if not need:
            return "open", None
        best = [d for d in degrees if DEGREE_LEVELS.get(d[0], 0) >= DEGREE_LEVELS[need]]
        if not best:
            return "open", None
        want = field_words(q.get("name") or "")
        if not want or need == "high_school":
            return "done", None
        if any(want & field_words("in " + (d[1] or "")) for d in best if d[1]):
            return "done", None
        if any(DEGREE_LEVELS[d[0]] > DEGREE_LEVELS[need] for d in best) and need in ("high_school", "associate"):
            return "done", None
        return "check", "You have a degree at this level. Check with the issuer that its field counts."
    if kind == "holds_credential":
        opts = set(q.get("refs") or []) | set(q.get("anyOf") or [])
        if opts & holds:
            return "done", None
        return "open", None
    return "open", None


WORK_YEAR_HOURS = 2087  # US Office of Personnel Management work year (source:world:opm-2087-hours)
WORK_YEAR_SOURCE = "source:world:opm-2087-hours"


def _typical(q, ch):
    """The typicalTime entry for the deepest place in the chain, else the default entry."""
    best, best_d = None, -1
    for e in q.get("typicalTime") or []:
        places = e.get("places")
        if not places:
            if best_d < 0:
                best, best_d = e, 0
            continue
        for p in places:
            if p in ch:
                d = len(ch) - ch.index(p)
                if d > best_d:
                    best, best_d = e, d
    return best


def _time(q, ch=()):
    """{'low','high'} in months with 'basis' and 'sources', or {'varies'}, {'none'} or {'ongoing'}."""
    kind = q.get("kind")
    if kind in ONGOING_KINDS:
        return {"ongoing": True}
    qt = q.get("quantity") or {}
    unit, val = qt.get("unit"), qt.get("value")
    out = None
    if unit == "years":
        out = {"low": val * 12, "high": val * 12, "basis": "record"}
    elif unit == "months":
        out = {"low": val, "high": val, "basis": "record"}
    elif unit == "hours" and qt.get("cap"):
        cap = qt["cap"]
        per = {"week": 52 / 12, "month": 1, "year": 1 / 12}.get(cap.get("per"))
        if per:
            m = val / (cap["value"] * per)
            out = {"low": m, "high": max(m, val / WORK_YEAR_HOURS * 24), "basis": "hours_cap",
                   "sources": [WORK_YEAR_SOURCE]}
    elif unit == "hours" and kind in ("supervised_hours", "experience_hours", "practicum", "volunteer", "training_program", "coursework"):
        out = {"low": val / WORK_YEAR_HOURS * 12, "high": val / WORK_YEAR_HOURS * 24, "basis": "hours",
               "sources": [WORK_YEAR_SOURCE], "note": "Assumes full-time to half-time work."}
    span = qt.get("minimumSpan")
    if span:
        floor = span["value"] * (12 if span["unit"] == "years" else 1)
        out = out or {"low": floor, "high": floor, "basis": "record"}
        out["low"], out["high"] = max(out["low"], floor), max(out["high"], floor)
    if not out:
        e = _typical(q, ch)
        if e:
            k = 12 if e["unit"] == "years" else 1
            out = {"low": e["low"] * k, "high": e["high"] * k, "basis": "typical",
                   "sources": [c["source"] for c in e["sources"]], "note": e.get("note")}
    if out:
        out["low"], out["high"] = round(out["low"], 1), round(out["high"], 1)
        return out
    if kind in ZERO_TIME_KINDS or unit in ("age", "score"):
        return {"none": True}
    if kind in ALONGSIDE_KINDS or q.get("timing") == "alongside":
        return {"alongside": True}
    return {"varies": True}


def _total_time(steps):
    by_order = {}
    not_counted = []
    for s in steps:
        if s["status"] == "done" or s["optional"]:
            continue
        t = s["time"]
        if t.get("varies"):
            not_counted.append(s["record"])
        elif "low" in t:
            lo, hi = by_order.get(s["order"], (0, 0))
            by_order[s["order"]] = (max(lo, t["low"]), max(hi, t["high"]))
    low = round(sum(v[0] for v in by_order.values()), 1)
    high = round(sum(v[1] for v in by_order.values()), 1)
    return {"lowMonths": low, "highMonths": high, "text": about(low, high) if high else None,
            "notCounted": not_counted, "excludes": "done and optional steps"}


def _half(x):
    return round(x * 2) / 2


def _yr(x):
    return f"{x:g}"


def about(low_m, high_m):
    """'about 4 years', 'about 6-8 years', 'about 3 months'."""
    if high_m < 12:
        lo, hi = round(low_m), round(high_m)
        if hi <= 1:
            return "under a month" if hi < 1 else "about a month"
        return f"about {hi} months" if lo == hi else f"about {max(lo, 1)}–{hi} months"
    lo, hi = _half(low_m / 12), _half(high_m / 12)
    lo = max(lo, 0.5)
    if lo == hi:
        return f"about {_yr(hi)} year" + ("" if hi == 1 else "s")
    return f"about {_yr(lo)}–{_yr(hi)} years"


def _fees(recs, kb, today, main_routes, steps, holds, ch):
    open_exam_refs, done_exam_refs = set(), set()
    for s in steps:
        q = recs[s["record"]]
        target = open_exam_refs if s["status"] != "done" else done_exam_refs
        for r in q.get("refs") or []:
            if r.startswith("exam:"):
                target.add(r)
    targets = set()
    for r in main_routes:
        targets.add(r["id"])
        if r.get("credential") and r["credential"] not in holds:
            targets.add(r["credential"])
    targets |= open_exam_refs
    ids = set()
    for r in main_routes:
        ids |= set(r.get("fees") or [])
    for f in recs.values():
        if f.get("type") == "fee" and f.get("for") in targets:
            ids.add(f["id"])
    groups = {}
    for fid in sorted(ids):
        f = recs.get(fid)
        if not f or f.get("for") in done_exam_refs or f.get("for") in holds:
            continue
        groups.setdefault((f.get("for"), f.get("stage"), f.get("per")), []).append(f)
    one_time, ongoing, other = [], [], []
    totals = {}
    for (for_, stage, per), fs in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        amts = sorted(f["amount"] for f in fs)
        cur = fs[0].get("currency")
        item = line(recs, kb, today, fs[0], stage=stage, per=per, currency=cur, low=amts[0], high=amts[-1],
                    records=[f["id"] for f in fs], waivedIf=[f["waivedIf"] for f in fs if f.get("waivedIf")],
                    audiences=sorted({f.get("audience") or "everyone" for f in fs}),
                    retakeNote=(per == "attempt"))
        item["stale"] = any(stale(f, kb, today) for f in fs)
        if stage in ONE_TIME_STAGES and per in ("once", "attempt", None):
            one_time.append(item)
            t = totals.setdefault(cur, [0, 0])
            t[0] += amts[0]
            t[1] += amts[-1]
        elif stage in ONGOING_STAGES or per in ("year", "period"):
            ongoing.append(item)
        else:
            other.append(item)
    unpublished = []
    for qn in recs.values():
        if qn.get("type") == "question" and qn.get("status") == "open" and set(qn.get("about") or []) & targets \
                and re.search(r"fee|cost|dues|price", (qn["id"] + " " + qn.get("name", "")).lower()):
            unpublished.append(line(recs, kb, today, qn, askOf=qn.get("askOf"), askOfName=(recs.get(qn.get("askOf") or "") or {}).get("name")))
    return {"oneTime": one_time, "ongoing": ongoing, "other": other,
            "atLeast": {c: {"low": v[0], "high": v[1]} for c, v in totals.items()},
            "unpublished": unpublished}


def _r100(x):
    """Round to the nearest 100, halves up (the same in the JavaScript engine)."""
    return math.floor(x / 100 + 0.5) * 100


def _school(recs, kb, today, steps, ch):
    """Typical tuition for the open degree steps: a sourced yearly range for the step's level in the
    deepest place that has one, times the step's typical length when it has one. Never part of the
    'at least' fee total: these are averages, not fees a member is sure to pay."""
    tuition = {}
    for t in recs.values():
        if t.get("type") == "tuition":
            tuition.setdefault(t["level"], []).append(t)
    items, missing, by_order = [], [], {}
    for s in steps:
        q = recs[s["record"]]
        if s["status"] == "done" or s["optional"] or q.get("kind") != "degree":
            continue
        levels = [l for l in (q.get("tuitionLevel") or []) if l != "secondary"]
        if q.get("tuitionLevel") == ["secondary"]:
            continue
        found = []
        for lv in levels:
            best, best_d = None, -1
            for t in tuition.get(lv, []):
                if t["place"] in ch:
                    d = len(ch) - ch.index(t["place"])
                    if d > best_d:
                        best, best_d = t, d
            found.append(best)
        # Associate degrees exist mainly in North American systems: where none is recorded, an
        # "associate's or bachelor's" step takes the cost of the other levels it allows.
        if "associate" in levels and len(levels) > 1:
            i = levels.index("associate")
            if found[i] is None and any(f for j, f in enumerate(found) if j != i):
                levels, found = levels[:i] + levels[i + 1:], found[:i] + found[i + 1:]
        if not levels or not all(found) or len({t["currency"] for t in found}) != 1:
            missing.append(line(recs, kb, today, q, levels=levels))
            continue
        cur = found[0]["currency"]
        low_y, high_y = min(t["low"] for t in found), max(t["high"] for t in found)
        tm = s["time"]
        if "low" in tm:
            low, high = _r100(low_y * tm["low"] / 12), _r100(high_y * tm["high"] / 12)
            key = (s["order"], cur)
            lo, hi = by_order.get(key, (0, 0))
            by_order[key] = (max(lo, low), max(hi, high))
        else:
            low = high = None
        items.append(line(recs, kb, today, q, levels=levels, currency=cur, perYear={"low": low_y, "high": high_y},
                          months=({"low": tm["low"], "high": tm["high"]} if "low" in tm else None), low=low, high=high,
                          tuition=[line(recs, kb, today, t, level=t["level"], basis=t["basis"], year=t["year"]) for t in found]))
    totals = {}
    for (_, cur), (lo, hi) in sorted(by_order.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        t = totals.setdefault(cur, [0, 0])
        t[0] += lo
        t[1] += hi
    return {"items": items, "missing": missing, "about": {c: {"low": v[0], "high": v[1]} for c, v in sorted(totals.items())}}


FUNDING_ORDER = ["grant", "scholarship", "fellowship", "stipend", "traineeship_grant", "loan_repayment", "loan_forgiveness", "discount", "loan", "finder"]
PROGRAM_ORDER = ["mentorship", "seminar", "clinical_learning", "training_access", "opportunity_matching", "fellowship"]
STATUS_ORDER = ["live", "pilot", "planned"]
PRACTICE_ORDER = ["scope", "liability", "business", "insurance", "records", "telehealth", "advertising"]


def _for_role(rec, R):
    """True when a funding, program, practice or signal record applies to this role: it names the role, the
    role's field or one of its other fields, or names neither roles nor fields."""
    roles, fields = rec.get("roles") or [], rec.get("fields") or []
    if not roles and not fields:
        return True
    return R["id"] in roles or R.get("field") in fields or any(f in fields for f in R.get("alsoIn") or [])


def _support(recs, kb, today, R, ch, steps):
    """What helps along the route, beside it rather than in it: ways to pay (funding), IPN programs that
    support a step, what to know before working on your own (practice), and where the role is heading
    (outlook). A record with step selectors shows on the open steps they match and is left out when none match;
    one without them applies to the whole route. Members still make their own applications and outreach."""
    open_steps = [s for s in steps if s["status"] != "done"]

    def orders(rec):
        levels, kinds, pts = rec.get("levels") or [], rec.get("stepKinds") or [], rec.get("projectTypes") or []
        if not levels and not kinds and not pts:
            return None
        out = []
        for s in open_steps:
            q = recs[s["record"]]
            if (levels and q.get("kind") == "degree" and any(l in levels for l in q.get("tuitionLevel") or [])) \
                    or (kinds and q.get("kind") in kinds) or (pts and any(p in pts for p in s.get("projectTypes") or [])):
                out.append(s["order"])
        return out

    funding, programs, practice, signals = [], [], [], []
    for r in sorted((r for r in recs.values() if r.get("type") in ("funding", "program", "practice", "signal")),
                    key=lambda r: r["id"]):
        t = r.get("type")
        if t not in ("funding", "program", "practice", "signal") or r.get("held") or not _for_role(r, R):
            continue
        if t == "signal":
            signals.append(line(recs, kb, today, r, summary=r.get("summary"), date=r.get("date")))
            continue
        if r.get("place") not in ch:
            continue
        if t == "practice":
            lic = r.get("licensed")
            if lic is not None and bool(R.get("licensed")) != lic:
                continue
            practice.append(line(recs, kb, today, r, topic=r.get("topic"), summary=r.get("summary")))
            continue
        o = orders(r)
        if o == []:
            continue
        if t == "funding":
            funding.append(line(recs, kb, today, r, kind=r.get("kind"), provider=r.get("provider"), url=r.get("url"),
                                covers=r.get("covers"), eligibility=r.get("eligibility"), amount=r.get("amount"), steps=o or []))
        else:
            programs.append(line(recs, kb, today, r, kind=r.get("kind"), status=r.get("status"), url=r.get("url"),
                                 does=r.get("does"), steps=o or []))
    funding.sort(key=lambda x: (FUNDING_ORDER.index(x["kind"]), x["name"]))
    programs.sort(key=lambda x: (STATUS_ORDER.index(x["status"]), PROGRAM_ORDER.index(x["kind"]), x["name"]))
    practice.sort(key=lambda x: (PRACTICE_ORDER.index(x["topic"]), x["name"]))
    signals.sort(key=lambda x: x["name"])
    signals.sort(key=lambda x: x["date"] or "", reverse=True)
    ol = R.get("outlook") or {}
    g = ol.get("growth")
    growth = None
    if g:
        growth = {"code": g["code"], "title": g["title"], "percent": g["percent"], "years": g["years"],
                  "sources": cite(recs, g)}
    return {"funding": funding, "ipn": programs, "practice": practice,
            "outlook": {"psychedelicWork": ol.get("psychedelicWork"), "why": ol.get("why"), "growth": growth, "signals": signals}}


_PT_INDEX = {}


def _project_types(recs, req_id):
    """Project types that satisfy a requirement: what hands-on experience counts, and who can supply it."""
    idx = _PT_INDEX.get(id(recs))
    if idx is None:
        idx = {}
        for p in recs.values():
            if p.get("type") == "projecttype":
                for q in p.get("satisfies") or []:
                    idx.setdefault(q, []).append(p["id"])
        _PT_INDEX.clear()
        _PT_INDEX[id(recs)] = idx
    return sorted(idx.get(req_id, []))


def _opportunities(recs, kb, today, R, ch, steps):
    local = [p for p in ch if p not in ("place:world", "place:eu")]
    related = set(R.get("related") or [])
    field = R.get("field")
    wanted = {pt for s in steps if s["status"] != "done" for pt in s.get("projectTypes") or []}

    def fld(rid):
        return (recs.get(rid) or {}).get("field")

    def tier(o):
        rel = set(o.get("relatedTo") or [])
        if R["id"] in rel:
            return 1
        if rel & related or set(o.get("offers") or []) & wanted:
            return 2
        if any(fld(x) == field for x in rel):
            return 3
        return 4

    # A country with states or provinces under it (the United States, Canada) gathers its
    # opportunities from every one of them, after anything recorded at the country level itself.
    kids = [] if not local else sorted(p["id"] for p in recs.values() if p.get("type") == "place" and p.get("parent") == local[0])
    scope = local + kids
    # Psychedelic organizations, plus any other organization that supplies experience one of this route's steps needs.
    # Organizations based elsewhere that take people from this place (an international network, a remote
    # volunteer program) come after the local ones, and only when they fit the role or offer what a step needs.
    def serves_here(o):
        return o.get("place") not in scope and bool(set(o.get("serves") or []) & set(ch))

    orgs = [o for o in recs.values() if o.get("type") == "organization"
            and (o.get("place") in scope or serves_here(o))
            and (o.get("psychedelic") or set(o.get("offers") or []) & wanted)]
    orgs = [o for o in orgs if not (serves_here(o) and tier(o) > 3)]
    orgs.sort(key=lambda o: (len(local) + 1 if serves_here(o) else min(scope.index(o["place"]), len(local)),
                             tier(o), o["name"].lower()))
    all_ = []
    for o in orgs:
        fits = [recs[x]["name"] for x in (o.get("relatedTo") or []) if x in recs and x.startswith("role:")]
        all_.append(line(recs, kb, today, o, kind=o.get("kind"), url=o.get("url"), tier=tier(o),
                         placeOf=o["place"], fits=fits, does=o.get("role"), offers=sorted(o.get("offers") or []),
                         careers=o.get("careers"), fromElsewhere=serves_here(o)))
    for o in all_:
        if o["tier"] > 3:
            continue
        # An organization that offers the project type a step needs goes on every such step.
        offered = [s for s in steps if s["status"] != "done" and set(o["offers"]) & set(s.get("projectTypes") or [])]
        if offered:
            for s in offered:
                s["opportunities"].append(o["record"])
            continue
        kinds = OPP_STEP_KINDS.get(o["kind"], set())
        for s in steps:
            if s["kind"] in kinds and s["status"] != "done":
                s["opportunities"].append(o["record"])
                break
    lead = [o for o in all_ if o["tier"] <= 3]
    return {"show": lead[:SHOW_FIRST], "more": lead[SHOW_FIRST:], "elsewhereInPlace": [o for o in all_ if o["tier"] == 4],
            "all": all_}


# ---------------------------------------------------------------- rendering

# The five parts of IPN Connect (plus schooling and the member's own life) in member words.
SUPPLY_WORDS = {"organization": "organizations doing this work", "posted": "recently posted jobs",
                "project": "IPN live projects", "fellowship": "the IPN Labs Fellowship",
                "school": "a degree, residency or training program", "self": "your own life and community"}

def money(cur, lo, hi):
    sym = {"USD": "$", "CAD": "CA$", "AUD": "A$", "GBP": "£", "EUR": "€"}.get(cur, cur + " ")
    f = lambda v: f"{sym}{v:,.0f}" if float(v).is_integer() else f"{sym}{v:,.2f}"
    return f(lo) if lo == hi else f"{f(lo)} to {f(hi)}"


def dur(months):
    if months >= 12:
        y = months / 12
        return f"{y:.1f}".rstrip("0").rstrip(".") + (" year" if y == 1 else " years")
    return f"{months:.1f}".rstrip("0").rstrip(".") + (" month" if months == 1 else " months")


def to_markdown(b):
    L, refs = [], []
    srcs = b.get("timeSources", {})

    def ref(item):
        for s in item.get("sources") or []:
            if s["id"] not in [r["id"] for r in refs]:
                refs.append(s)
        n = [i + 1 for i, r in enumerate(refs) if r["id"] in {s["id"] for s in item.get("sources") or []}]
        tag = "".join(f"[{x}]" for x in n) or "[no source]"
        if item.get("secondary"):
            tag += " (secondary source)"
        if item.get("stale"):
            tag += f" (last checked {item.get('checked')}, may have changed)"
        return tag

    L.append(f"# {b['role']['name']} in {b['place']['name']}")
    a = b["asked"]
    have = [f"{lvl.replace('_', ' ')}{(' in ' + fld) if fld else ''}" for lvl, fld in a["degrees"]] + a["holds"]
    L.append(f"What you told us: {', '.join(have) if have else 'nothing yet'}.")
    for n in b["notes"]:
        if n["kind"] in ("unbuilt", "no_license_here", "no_route"):
            L.append(f"\n> {n['text']}")

    L.append("\n## Opportunities that fit you")
    o = b["opportunities"]
    if o["show"]:
        for x in o["show"]:
            away = ' Based elsewhere; takes people from here.' if x.get('fromElsewhere') else ''
            L.append(f"- **{x['name']}** ({x['kind'].replace('_', ' ')}). {x['does'] or ''}{away} Fits: {', '.join(x['fits'][:4])}. {ref(x)}")
        if o["more"]:
            L.append(f"- Show more: {len(o['more'])} more")
    for n in b["notes"]:
        if n["kind"] in ("no_opportunities", "opportunities_pending", "opportunities_by_state"):
            L.append(n["text"])
    if o["elsewhereInPlace"]:
        L.append(f"- More in {b['place']['name']}: {len(o['elsewhereInPlace'])} other organizations")

    if b["law"]:
        L.append("\n## The law here")
        for x in b["law"]:
            L.append(f"- {x['summary'] or x['name']} {ref(x)}")

    L.append("\n## Your route")
    if b["alreadyHeld"]:
        L.append("You already hold what this route earns.")
    for x in b["routes"]:
        L.append(f"Route: {x['name']} ({x['kind']}) {ref(x)}")
    names = {x["record"]: x["name"] + (" (based elsewhere)" if x.get("fromElsewhere") else "") for x in b["opportunities"]["all"]}
    for s in b["steps"]:
        mark = {"done": "Done", "check": "Check", "open": ""}[s["status"]]
        t = s["time"]
        tt = about(t["low"], t["high"]) if "low" in t else "length not counted" if t.get("varies") else "alongside other steps" if t.get("alongside") else "ongoing" if t.get("ongoing") else ""
        if t.get("sources"):
            ts = [srcs[x] for x in t["sources"] if x in srcs]
            if ts:
                tt += " " + ref({"sources": ts, "secondary": any(x["tier"] == "secondary" for x in ts)})
        bits = [f"{s['order']}. {('[' + mark + '] ') if mark else ''}{s['name']}"]
        if s["optional"]:
            bits.append("(optional)")
        if tt and s["status"] != "done":
            bits.append(f"· {tt}")
        bits.append(ref(s))
        L.append(" ".join(bits))
        if s["statusNote"]:
            L.append(f"    - {s['statusNote']}")
        if s["conditions"]:
            L.append(f"    - Note: {s['conditions']}")
        for q in s["questions"]:
            L.append(f"    - Open question: {q['name']} Ask: {q.get('askOfName') or q['askOf']}. {ref(q)}")
        for c in s["changes"]:
            L.append(f"    - A change is coming: {c['name']} ({c['status'].replace('_', ' ')}) {ref(c)}")
        for oid in s["opportunities"]:
            L.append(f"    - Where you can do this: {names[oid]}")
        if s["status"] != "done" and not s["opportunities"]:
            for pt in s.get("projectTypes") or []:
                p = b["projectTypes"][pt]
                L.append(f"    - What counts: {p['name']}. {p['does']} Who supplies it: {', '.join(SUPPLY_WORDS[x] for x in p['supplies'])}.")

    L.append("\n## Totals")
    t = b["totals"]["time"]
    tl = t["text"].capitalize() if t["text"] else "Not enough recorded to estimate"
    stepnames = {x["record"]: x["name"] for x in b["steps"]}
    if t["notCounted"]:
        tl += ", not counting: " + "; ".join(stepnames[r] for r in t["notCounted"])
    L.append(f"- Time: {tl}. Full-time study is assumed where noted; done and optional steps are left out.")
    f = b["totals"]["fees"]
    if f["atLeast"]:
        parts = [money(c, v["low"], v["high"]) for c, v in f["atLeast"].items()]
        tail = ", plus fees the issuer doesn't publish" if f["unpublished"] else ""
        L.append(f"- One-time fees: at least {' and '.join(parts)}{tail}.")
    elif f["unpublished"]:
        L.append("- One-time fees: not published by the issuer.")
    else:
        L.append("- One-time fees: none recorded for this route.")
    for x in f["oneTime"]:
        extra = " (each attempt; a retake costs it again)" if x["retakeNote"] else ""
        aud = " (member to non-member)" if len(x["audiences"]) > 1 else ""
        L.append(f"    - {x['name']}: {money(x['currency'], x['low'], x['high'])}{aud}{extra} {ref(x)}")
        for w in x["waivedIf"]:
            L.append(f"        - You may qualify for a waiver if: {w}")
    for x in f["ongoing"]:
        L.append(f"- Ongoing: {x['name']}: {money(x['currency'], x['low'], x['high'])} per {x['per'] or 'period'} {ref(x)}")
    sc = b["totals"]["school"]
    if sc["about"]:
        L.append(f"- School, typical tuition: {' and '.join(money(c, v['low'], v['high']) for c, v in sc['about'].items())}. "
                 "Averages from official statistics, not a quote; scholarships, aid and living costs are not included.")
    elif sc["items"] or sc["missing"]:
        L.append("- School, typical tuition: not enough recorded to total.")
    for x in sc["items"]:
        per = money(x["currency"], x["perYear"]["low"], x["perYear"]["high"]) + " a year"
        tot = f"about {money(x['currency'], x['low'], x['high'])} over the typical length ({per})" if x["low"] is not None \
            else f"{per}; no typical length recorded"
        L.append(f"    - {x['name']}: {tot}. {x['tuition'][0]['basis']} {ref(x['tuition'][0])}")
    for x in sc["missing"]:
        L.append(f"    - {x['name']}: tuition not recorded yet for this place or level. {ref(x)}")
    for q in f["unpublished"]:
        L.append(f"- Not published: {q['name']} Ask: {q.get('askOfName') or q['askOf']}. {ref(q)}")

    if b["waivers"]:
        L.append("\n## You may qualify for")
        for w in b["waivers"]:
            L.append(f"- {w['name']} ({w['kind']}). {w['summary'] or ''} {ref(w)}")
    if b.get("funding"):
        L.append("\n## Ways to pay")
        for x in b["funding"]:
            L.append(f"- {x['name']} ({x['kind'].replace('_', ' ')}). {x['covers'] or ''} {x['eligibility'] or ''} {ref(x)}")
    if b.get("ipn"):
        L.append("\n## Support from IPN")
        for x in b["ipn"]:
            L.append(f"- {x['name']} ({x['status']}). {x['does'] or ''} {ref(x)}")
    if b.get("practice"):
        L.append("\n## If you work on your own")
        for x in b["practice"]:
            L.append(f"- {x['name']}. {x['summary'] or ''} {ref(x)}")
    ol = b.get("outlook") or {}
    if ol.get("why") or ol.get("growth") or ol.get("signals"):
        L.append("\n## Where this career is heading")
        if ol.get("why"):
            L.append(ol["why"])
        g = ol.get("growth")
        if g:
            L.append(f"- United States jobs as {g['title'].lower()}: {g['percent']:+}% expected over {g['years']} (3.5% for all jobs). {ref(g)}")
        for x in ol.get("signals") or []:
            L.append(f"- {x['date']}: {x['name']}. {x['summary'] or ''} {ref(x)}")
    if b["otherRoutes"]:
        L.append("\n## Other ways in")
        for r in b["otherRoutes"]:
            L.append(f"- {r['name']} ({r['kind'].replace('_', ' ')}, {r['steps']} steps) {ref(r)}")

    L.append("\n## Sources")
    for i, s in enumerate(refs, 1):
        tier = " (secondary)" if s["tier"] == "secondary" else ""
        L.append(f"{i}. [{s['name']}]({s['url']}){tier}")
    L.append(f"\nData last checked {b['dataAsOf']}. Not legal or licensing advice.")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--role", required=True)
    ap.add_argument("--place", required=True)
    ap.add_argument("--degree", action="append", default=[], help="level[:field], e.g. bachelors:psychology")
    ap.add_argument("--holds", action="append", default=[])
    ap.add_argument("--today")
    ap.add_argument("--format", choices=["json", "md"], default="md")
    a = ap.parse_args(argv)
    kb = load()
    degrees = [tuple((d.split(":", 1) + [""])[:2]) for d in a.degree]
    for lvl, _ in degrees:
        if lvl not in DEGREE_LEVELS:
            ap.error(f"degree level must be one of {', '.join(DEGREE_LEVELS)}")
    b = breakdown(kb, a.role, a.place, degrees, a.holds, a.today)
    print(json.dumps(b, indent=1, ensure_ascii=False) if a.format == "json" else to_markdown(b))
    return 0


if __name__ == "__main__":
    sys.exit(main())
