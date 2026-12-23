#!/usr/bin/env python3
"""Check the Find Your Pathway knowledge base.

Usage:
  python3 library/kb/tools/validate_kb.py                 # check library/kb/records
  python3 library/kb/tools/validate_kb.py --records DIR   # check another folder (tests use this)
  python3 library/kb/tools/validate_kb.py --write-format  # rewrite files in the house format
  python3 library/kb/tools/validate_kb.py --today 2027-01-15

Standard library only (Python 3.9+), so anyone can run it without installing anything.

What it checks:
  1. Every record matches kb.schema.json (fields, types, allowed values, id patterns).
  2. Ids are unique, start with the record's type, and carry the record's place.
  3. Every reference points at a record that exists and is the right type.
  4. Records sit in the folder for their place, largest to smallest:
     records/us/ holds national records, records/us/nj/ holds New Jersey's.
  5. Files are JSON arrays sorted by id, written with indent=1 and sorted keys, so
     pull request diffs stay small.
  6. Every acronym a member reads is explained (a term record, an abbrev, or spelled
     out in a name), so nothing reaches a member as unexplained letters.
  7. Upkeep: which records are past their re-check date, and which are governed by a
     rule change that has been proposed or adopted but is not in force yet.

Exit code 0 means no errors (warnings and due re-checks may still be listed).
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.dirname(HERE)
SCHEMA_PATH = os.path.join(KB, "schema", "kb.schema.json")
RECHECK_PATH = os.path.join(KB, "recheck.json")
DEFAULT_RECORDS = os.path.join(KB, "records")


# Which record types each reference field may point at. None means any type.
REF_TARGETS = {
    ("rule", "related"): {"rule"},
    ("issuer", "parent"): {"issuer"},
    ("credential", "issuer"): {"issuer", "organization"},
    ("credential", "rules"): {"rule"},
    ("requirement", "refs"): None,
    ("requirement", "anyOf"): None,
    ("route", "credential"): {"credential"},
    ("route", "role"): {"role"},
    ("role", "credentials"): {"credential"},
    ("role", "related"): {"role"},
    ("role", "licenseVia"): {"role"},
    ("role", "distinctions.role"): {"role"},
    ("route", "from"): {"credential"},
    ("route", "steps.requirement"): {"requirement"},
    ("route", "fees"): {"fee"},
    ("fee", "for"): {"credential", "exam", "route"},
    ("exam", "administrator"): {"organization", "issuer"},
    ("exam", "acceptedFor"): {"credential"},
    ("rule", "governs"): None,
    ("rule", "replaces"): {"rule"},
    ("standard", "publisher"): {"organization", "issuer"},
    ("standard", "appliesTo"): {"credential", "issuer", "organization"},
    ("organization", "relatedTo"): None,
    ("organization", "offers"): {"projecttype"},
    ("organization", "serves"): {"place"},
    ("projecttype", "satisfies"): {"requirement"},
    ("question", "about"): None,
    ("funding", "roles"): {"role"},
    ("program", "roles"): {"role"},
    ("program", "projectTypes"): {"projecttype"},
    ("practice", "roles"): {"role"},
    ("signal", "roles"): {"role"},
    ("term", "refs"): None,
}

# Text a member reads. Every acronym in these fields must be explained somewhere:
# a term record, a credential's abbrev, or spelled out in a name as "Full Name (ACR)".
MEMBER_TEXT = ("name", "basis", "does", "deliverable", "hosts", "supervisor", "summary", "scope", "role", "notes", "definition", "difference", "conditions", "stands", "citation",
               "covers", "eligibility", "provider", "why")
ACRONYM = re.compile(r"(?<![A-Za-z0-9&-])([A-Z][A-Z0-9&]{1,9})(?:s)?(?![A-Za-z0-9&])")
ROMAN = {"II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII"}


def acronym_check(records):
    known = set()
    for _, rec in records:
        if rec.get("type") == "term":
            known.add(rec.get("name"))
        if rec.get("abbrev"):
            known.update(re.split(r"[ /]+", rec["abbrev"]))
        for m in re.findall(r"\(([^()]+)\)", rec.get("name", "")):
            known.update(x.strip() for x in re.split(r"[,/;]| or | and ", m))
    errors = []
    for where, rec in records:
        if rec.get("type") in ("source", "place"):
            continue
        texts = [rec.get(k) for k in MEMBER_TEXT if isinstance(rec.get(k), str)]
        texts += [e["note"] for e in rec.get("typicalTime") or [] if isinstance(e, dict) and e.get("note")]
        texts += [d.get("difference", "") for d in rec.get("distinctions", []) if isinstance(d, dict)]
        if isinstance(rec.get("outlook"), dict):
            texts += [rec["outlook"].get("why", ""), (rec["outlook"].get("growth") or {}).get("title", "")]
        found = set()
        for t in texts:
            for a in ACRONYM.findall(t):
                for part in a.split("-"):
                    if part and part not in known and re.sub(r"\d+$", "", part) not in known and part not in ROMAN and not part.isdigit():
                        found.add(part)
        for a in sorted(found):
            errors.append(f"{where}: acronym '{a}' is not explained; add a term record for it (records/<place>/glossary.json)")
    return errors


# ---------------------------------------------------------------- schema checks

class SchemaChecker:
    """Implements the slice of JSON Schema that kb.schema.json uses."""

    def __init__(self, schema):
        self.schema = schema
        self.defs = schema["$defs"]

    def resolve(self, node):
        while "$ref" in node:
            node = self.defs[node["$ref"].split("/")[-1]]
        return node

    def check(self, value, node, path, errors):
        node = self.resolve(node)
        if "allOf" in node:
            for sub in node["allOf"]:
                self.check(value, sub, path, errors)
        if "const" in node and value != node["const"]:
            errors.append(f"{path}: must be {node['const']!r}")
        if "enum" in node and value not in node["enum"]:
            errors.append(f"{path}: {value!r} is not one of {node['enum']}")
        t = node.get("type")
        if t and not _type_ok(value, t):
            errors.append(f"{path}: should be {t}")
            return
        if isinstance(value, str):
            if "pattern" in node and not re.search(node["pattern"], value):
                errors.append(f"{path}: {value!r} does not match {node['pattern']}")
            if len(value) < node.get("minLength", 0):
                errors.append(f"{path}: is empty")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "minimum" in node and value < node["minimum"]:
                errors.append(f"{path}: below minimum {node['minimum']}")
        if isinstance(value, list):
            if len(value) < node.get("minItems", 0):
                errors.append(f"{path}: needs at least {node['minItems']} item(s)")
            if "items" in node:
                for i, item in enumerate(value):
                    self.check(item, node["items"], f"{path}[{i}]", errors)
        if isinstance(value, dict):
            for key in node.get("required", []):
                if key not in value:
                    errors.append(f"{path}: missing '{key}'")
            props = node.get("properties", {})
            for key, sub in props.items():
                if key in value:
                    self.check(value[key], sub, f"{path}.{key}", errors)
            if node.get("additionalProperties") is False:
                for key in value:
                    if key not in props:
                        errors.append(f"{path}: unknown field '{key}'")

    def check_record(self, rec, path):
        errors = []
        rtype = rec.get("type") if isinstance(rec, dict) else None
        if rtype not in self.defs or rtype in ("base",):
            return [f"{path}: unknown or missing type {rtype!r}"]
        node = self.defs[rtype]
        self.check(rec, node, path, errors)
        # Records built on 'base' are strict too: only base fields plus their own.
        if "allOf" in node:
            allowed = set(self.defs["base"]["properties"]) | set(node.get("properties", {}))
            for key in rec:
                if key not in allowed:
                    errors.append(f"{path}: unknown field '{key}'")
        return errors


def _type_ok(value, t):
    return {
        "string": isinstance(value, str),
        "number": isinstance(value, (int, float)) and not isinstance(value, bool),
        "integer": isinstance(value, int) and not isinstance(value, bool),
        "boolean": isinstance(value, bool),
        "array": isinstance(value, list),
        "object": isinstance(value, dict),
    }[t]


# ---------------------------------------------------------------- loading

def house_format(records):
    ordered = sorted(records, key=lambda r: r.get("id", "") if isinstance(r, dict) else "")
    return json.dumps(ordered, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def load(records_dir, write_format=False):
    records, problems = [], []
    for root, _dirs, files in sorted(os.walk(records_dir)):
        for name in sorted(files):
            if not name.endswith(".json"):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, records_dir)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                problems.append(f"{rel}: not valid JSON ({exc})")
                continue
            if not isinstance(data, list):
                problems.append(f"{rel}: must be a JSON array of records")
                continue
            formatted = house_format(data)
            if text != formatted:
                if write_format:
                    with open(path, "w", encoding="utf-8") as fh:
                        fh.write(formatted)
                else:
                    problems.append(f"{rel}: not in house format (run with --write-format)")
            for i, rec in enumerate(data):
                records.append((f"{rel}[{i}]", rec))
    return records, problems


# ---------------------------------------------------------------- cross-record checks

def iter_refs(rec):
    rtype = rec.get("type")
    for (t, field), allowed in REF_TARGETS.items():
        if t != rtype:
            continue
        if "." in field:
            outer, inner = field.split(".", 1)
            for i, item in enumerate(rec.get(outer, [])):
                if isinstance(item, dict) and inner in item:
                    yield f"{outer}[{i}].{inner}", item[inner], allowed
            continue
        val = rec.get(field)
        if isinstance(val, str):
            yield field, val, allowed
        elif isinstance(val, list):
            for i, v in enumerate(val):
                yield f"{field}[{i}]", v, allowed


def typical_time_check(records, by_id):
    """typicalTime entries: sources must be source records, places must exist, low <= high."""
    errors = []
    for where, rec in records:
        for i, e in enumerate(rec.get("typicalTime") or []):
            at = f"{where}.typicalTime[{i}]"
            for c in e.get("sources") or []:
                tgt = by_id.get(c.get("source"))
                tgt = tgt[-1] if isinstance(tgt, tuple) else tgt
                if not tgt or tgt.get("type") != "source":
                    errors.append(f"{at}: {c.get('source')} is not a source record")
            for p in e.get("places") or []:
                if p not in by_id:
                    errors.append(f"{at}: {p} does not exist")
            if e.get("low", 0) > e.get("high", 0):
                errors.append(f"{at}: low is more than high")
    return errors


def place_segment(place_id):
    return place_id.split(":", 1)[1] if place_id else None


def folder_place(where):
    """records/us/nj/credentials.json -> place:us-nj. Files at the top level have no place."""
    parts = where.split("[")[0].split(os.sep)[:-1]
    return "place:" + "-".join(parts) if parts else None


LIBRARY_PATH = os.path.join(os.path.dirname(KB), "resources.json")


def library_ids():
    try:
        with open(LIBRARY_PATH, encoding="utf-8") as fh:
            return {r.get("id") for r in json.load(fh)}
    except (OSError, ValueError):
        return None


def cross_check(records):
    errors, by_id = [], {}
    library = library_ids()
    for where, rec in records:
        rid = rec.get("id")
        if rid in by_id:
            errors.append(f"{where}: duplicate id {rid} (also at {by_id[rid][0]})")
        else:
            by_id[rid] = (where, rec)

    for where, rec in records:
        rtype, rid = rec.get("type"), rec.get("id", "")
        parts = rid.split(":")
        expected = folder_place(where)
        own = rec.get("id") if rtype == "place" else rec.get("place")
        if expected is None:
            errors.append(f"{where}: put this file in its place's folder, for example records/us/ or records/us/nj/")
        elif own and own != expected:
            errors.append(f"{where}: belongs in the folder for {own}, not {expected}")
        if rtype == "place":
            parent = rec.get("parent")
            if parent and parent not in by_id:
                errors.append(f"{where}: parent {parent} has no place record")
            if expected and "-" in expected and parent != expected.rsplit("-", 1)[0]:
                errors.append(f"{where}: parent should be {expected.rsplit('-', 1)[0]}, the folder above")
            continue
        if parts[0] != rtype:
            errors.append(f"{where}: id {rid} should start with '{rtype}:'")
        place = rec.get("place")
        if place:
            if place not in by_id:
                errors.append(f"{where}: place {place} has no place record")
            if len(parts) == 3 and parts[1] != place_segment(place):
                errors.append(f"{where}: id {rid} should carry its place '{place_segment(place)}'")
        elif rtype != "source":
            errors.append(f"{where}: missing place")

        for field, ref, allowed in iter_refs(rec):
            target = by_id.get(ref)
            if not target:
                errors.append(f"{where}.{field}: {ref} does not exist")
            elif allowed and target[1].get("type") not in allowed:
                errors.append(f"{where}.{field}: {ref} is a {target[1].get('type')}, expected {sorted(allowed)}")

        if rtype == "route" and not rec.get("credential") and not rec.get("role"):
            errors.append(f"{where}: a route must name a credential, a role, or both")
        for i, sup in enumerate(rec.get("supports", [])):
            if not isinstance(sup, dict) or not ({"library", "ref", "url"} & set(sup)):
                errors.append(f"{where}.supports[{i}]: needs a library id, a ref or a url")
                continue
            if "ref" in sup and sup["ref"] not in by_id:
                errors.append(f"{where}.supports[{i}]: {sup['ref']} does not exist")
            if "library" in sup and library is not None and sup["library"] not in library:
                errors.append(f"{where}.supports[{i}]: library entry '{sup['library']}' is not in library/resources.json")
        if rtype == "role" and isinstance(rec.get("outlook"), dict):
            for i, c in enumerate((rec["outlook"].get("growth") or {}).get("sources") or []):
                src = by_id.get(c.get("source"))
                if not src or src[1].get("type") != "source":
                    errors.append(f"{where}.outlook.growth.sources[{i}]: {c.get('source')} is not a source")
        if rtype == "source":
            continue
        # Source tiers are recorded but not enforced yet (held, Dec 2 2026).
        for i, c in enumerate(rec.get("sources", [])):
            src = by_id.get(c.get("source"))
            if not src:
                errors.append(f"{where}.sources[{i}]: {c.get('source')} does not exist")
            elif src[1].get("type") != "source":
                errors.append(f"{where}.sources[{i}]: {c.get('source')} is not a source")
    return errors, by_id


# ---------------------------------------------------------------- upkeep

def cycle_days(rec, recheck):
    if "recheckDays" in rec:
        return rec["recheckDays"]
    days = recheck["days"]
    if rec.get("psychedelic"):
        return days["psychedelic"]
    if rec.get("type") == "requirement" and rec.get("kind") in recheck["applicationRequirementKinds"]:
        return days["fee"]
    return days.get(rec.get("type"), 365)


def parse_date(s):
    return dt.date.fromisoformat(s) if s else None


def upkeep(records, by_id, recheck, today):
    due, warnings = [], []
    pending_rules = {rid for rid, (_, r) in by_id.items()
                     if r.get("type") == "rule" and r.get("status") in ("proposed", "adopted_pending")}
    watched = {}
    for rid in pending_rules:
        for g in by_id[rid][1].get("governs", []):
            watched.setdefault(g, []).append(rid)

    for where, rec in records:
        rtype, rid = rec.get("type"), rec.get("id")
        if rtype == "place":
            continue
        stamp = rec.get("retrieved") if rtype == "source" else rec.get("checked")
        checked = parse_date(stamp)
        if checked and checked > today:
            warnings.append(f"{rid}: checked date {checked} is in the future")
        if checked:
            when = checked + dt.timedelta(days=cycle_days(rec, recheck))
        else:
            when = None
        if when and when <= today:
            due.append((when, rid, "re-check due"))
        if rid in watched:
            due.append((today, rid, "rule change pending: " + ", ".join(sorted(watched[rid]))))
    for rid in sorted(pending_rules):
        r = by_id[rid][1]
        warnings.append(f"{rid}: {r.get('status')} {r.get('citation')}"
                        + (f", effective {r['effective']}" if r.get("effective") else ""))
    return sorted(due), warnings


# ---------------------------------------------------------------- coverage

COVERAGE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "coverage.json")


def coverage_check(records, by_id, path=COVERAGE_PATH):
    """Every place marked complete must cover each core role and carry the required rules.

    A gap is allowed only when tools/coverage.json names an existing record that explains it.
    Open questions cannot stand in for a core license: research the board first."""
    errors = []
    if not os.path.exists(path):
        return errors
    with open(path, encoding="utf-8") as fh:
        cov = json.load(fh)
    roles_by_place = {}
    for _, rec in records:
        if rec.get("type") == "route" and rec.get("credential") and rec.get("role"):
            cred = by_id.get(rec["credential"])
            if cred:
                roles_by_place.setdefault(place_segment(cred[1].get("place", "")), set()).add(rec["role"])
    rule_ids = {rid for rid, (_, r) in by_id.items() if r.get("type") == "rule"}
    for seg in cov.get("complete", []):
        exceptions = cov.get("exceptions", {}).get(seg, {})
        for name, ref in exceptions.items():
            if ref not in by_id:
                errors.append(f"coverage {seg}: exception for {name} points to {ref}, which does not exist")
        have = roles_by_place.get(seg, set())
        for name, roles in cov.get("core_roles", {}).items():
            if not have & set(roles) and name not in exceptions:
                errors.append(f"coverage {seg}: no {name} license; research the board and add it, or record why the state has none")
        for slug in cov.get("required_rules", []):
            if f"rule:{seg}:{slug}" not in rule_ids:
                errors.append(f"coverage {seg}: missing rule:{seg}:{slug}")
    return errors


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--records", default=DEFAULT_RECORDS)
    ap.add_argument("--today", help="YYYY-MM-DD, for testing")
    ap.add_argument("--write-format", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="only print errors")
    args = ap.parse_args(argv)

    today = parse_date(args.today) if args.today else dt.date.today()
    with open(SCHEMA_PATH, encoding="utf-8") as fh:
        checker = SchemaChecker(json.load(fh))
    with open(RECHECK_PATH, encoding="utf-8") as fh:
        recheck = json.load(fh)

    records, errors = load(args.records, args.write_format)
    for where, rec in records:
        errors.extend(checker.check_record(rec, where))
    cross, by_id = cross_check(records)
    errors.extend(cross)
    errors.extend(acronym_check(records))
    errors.extend(typical_time_check(records, by_id))
    if os.path.abspath(args.records) == os.path.abspath(DEFAULT_RECORDS):
        errors.extend(coverage_check(records, by_id))
    due, warnings = upkeep(records, by_id, recheck, today)
    opps_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "opportunities-checked.json")
    if os.path.abspath(args.records) == os.path.abspath(DEFAULT_RECORDS) and os.path.exists(opps_path):
        with open(opps_path, encoding="utf-8") as fh:
            opps = json.load(fh)
        when = parse_date(opps.get("asOf")) + dt.timedelta(days=recheck.get("placeOpportunitySearch", 90))
        if when <= today:
            due.append((when, "opportunities-checked", f"search {len(opps.get('places', []))} places again for new opportunities"))
            due.sort()

    counts = {}
    for _, rec in records:
        counts[rec.get("type")] = counts.get(rec.get("type"), 0) + 1
    print(f"{len(records)} records in {os.path.relpath(args.records)}: "
          + (", ".join(f"{n} {t}" for t, n in sorted(counts.items())) or "none"))
    for e in errors:
        print("ERROR  " + e)
    if not args.quiet:
        for w in warnings:
            print("WARN   " + w)
        for when, rid, why in due:
            print(f"DUE    {rid}: {why} (since {when})")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s), {len(due)} due")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
