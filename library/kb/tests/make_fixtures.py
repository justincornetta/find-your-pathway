#!/usr/bin/env python3
"""Rebuild the test fixtures. Everything here is invented (place:zz-test) and is not member data."""
import json
import os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
P = "place:zz-test"


def rec(rid, **kw):
    base = {"place": P, "checked": "2026-12-01",
            "sources": [{"source": "source:zz-test:rules", "locator": "section 1"}]}
    base.update(kw)
    base["id"] = rid
    base["type"] = rid.split(":")[0]
    return base


def dump(path, records):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(sorted(records, key=lambda r: r["id"]), indent=1, sort_keys=True, ensure_ascii=False) + "\n")


NATIONAL = "place:zz"


def national(rid, **kw):
    r = rec(rid, **kw)
    r["place"] = NATIONAL
    r["sources"] = [{"source": "source:zz:act", "locator": "section 2"}]
    return r


fee = rec("fee:zz-test:lc-application", name="LC application fee", stage="application", amount=100, currency="USD", per="once")
fee["for"] = "credential:zz-test:lc"

# Largest to smallest: national records in zz/, state records in zz/test/.
VALID = {
    "zz": [
        {"id": NATIONAL, "type": "place", "name": "Testland (fixture)", "level": "country"},
        {"id": "source:zz:act", "type": "source", "name": "Testland Controlled Substances Act (fixture)", "url": "https://example.org/act",
         "tier": "primary", "kind": "statute", "retrieved": "2026-12-01", "place": NATIONAL},
        national("rule:zz:scheduling", name="National scheduling of test compound", citation="T.C. 21", kind="scheduling",
                 status="in_force", psychedelic=True, checked="2026-11-20", substances=["psilocybin"], governs=["credential:zz-test:facilitator"]),
        national("exam:zz:counselor-exam", name="National Counselor Exam", administrator="organization:zz:exam-co",
                 acceptedFor=["credential:zz-test:lc"]),
        national("organization:zz:exam-co", name="Exam Co", kind="exam_vendor", url="https://example.org/exam"),
        national("term:zz:lc", name="LC", stands="Licensed Counselor", definition="The fixture's counselor license.",
                 url="https://example.org/board", refs=["credential:zz-test:lc"]),
    ],
    "zz/test": [
        {"id": P, "type": "place", "name": "Test State (fixture)", "level": "state", "parent": NATIONAL},
        {"id": "source:zz-test:rules", "type": "source", "name": "Test State Counselor Rules (fixture)", "url": "https://example.org/rules",
         "tier": "primary", "kind": "regulation", "retrieved": "2026-12-01", "place": P, "watch": "https://example.org/rulemaking"},
        {"id": "source:zz-test:mirror", "type": "source", "name": "Mirror of the rules (fixture)", "url": "https://example.org/mirror",
         "tier": "secondary", "kind": "regulation", "retrieved": "2026-12-01", "place": P},
        rec("issuer:zz-test:board", name="Test Counseling Board", kind="board", url="https://example.org/board"),
        rec("issuer:zz-test:committee", name="Test Facilitation Committee", kind="committee", parent="issuer:zz-test:board"),
        rec("rule:zz-test:counselor-act", name="Test Counselor Act", citation="T.S.A. 1:1", kind="statute", status="in_force",
            governs=["credential:zz-test:lc"]),
        rec("rule:zz-test:2027-amendments", name="Proposed amendments", citation="T.A.C. 2:2", kind="regulation", status="proposed",
            governs=["credential:zz-test:lc"], effective="2027-06-01"),
        rec("credential:zz-test:lc", name="Licensed Counselor", abbrev="LC", kind="license", issuer="issuer:zz-test:board", independent=True,
            renewal={"periodMonths": 24, "ce": {"value": 40, "unit": "hours"}}, codes={"soc": "21-1018"}, rules=["rule:zz-test:counselor-act"],
            sources=[{"source": "source:zz-test:rules", "locator": "section 1"}, {"source": "source:zz-test:mirror"}]),
        rec("credential:zz-test:facilitator", name="Test Facilitator", kind="license", issuer="issuer:zz-test:committee",
            psychedelic=True, checked="2026-10-01"),
        rec("requirement:zz-test:degree", name="Master's degree", kind="degree", summary="A counseling master's of 60 credits.",
            quantity={"value": 60, "unit": "credits"}),
        rec("requirement:zz-test:hours", name="Supervised hours", kind="supervised_hours",
            summary="3,000 supervised hours over at least two years.",
            quantity={"value": 3000, "unit": "hours", "cap": {"value": 1500, "per": "year"}, "minimumSpan": {"value": 2, "unit": "years"}}),
        rec("requirement:zz-test:exam", name="Pass the national exam", kind="exam", summary="Pass the national counselor exam.",
            refs=["exam:zz:counselor-exam"]),
        rec("route:zz-test:lc-original", name="LC by original application", credential="credential:zz-test:lc", kind="original",
            steps=[{"requirement": "requirement:zz-test:degree", "order": 1},
                   {"requirement": "requirement:zz-test:hours", "order": 2},
                   {"requirement": "requirement:zz-test:exam", "order": 2}],
            fees=["fee:zz-test:lc-application"]),
        fee,
        rec("standard:zz-test:ethics", name="Test Code of Ethics", kind="ethics_code", publisher="organization:zz:exam-co",
            binding=True, appliesTo=["credential:zz-test:lc"]),
        rec("route:zz-test:researcher-typical", name="Typical road into research", role="role:world:researcher", kind="typical",
            steps=[{"requirement": "requirement:zz-test:degree", "order": 1}],
            supports=[{"url": "https://example.org/fellowship", "label": "A fellowship", "why": "Funds the first research year"}]),
        rec("question:zz-test:training-out-of-state", name="Is out-of-state facilitator training accepted?",
            about=["credential:zz-test:facilitator"], status="open", askOf="issuer:zz-test:committee"),
    ],
}

VALID["world"] = [
    {"id": "place:world", "type": "place", "name": "World", "level": "world"},
    {"id": "source:world:onet", "type": "source", "name": "O*NET (fixture)", "url": "https://example.org/onet", "tier": "primary",
     "kind": "dataset", "retrieved": "2026-12-01", "place": "place:world"},
    {"id": "role:world:researcher", "type": "role", "name": "Researcher", "place": "place:world", "field": "research",
     "summary": "Designs and runs studies.", "checked": "2026-12-01", "sources": [{"source": "source:world:onet"}],
     "related": [], "credentials": ["credential:zz-test:lc"]},
    {"id": "role:world:coordinator", "type": "role", "name": "Coordinator", "place": "place:world", "field": "research",
     "summary": "Runs studies day to day.", "checked": "2026-12-01", "sources": [{"source": "source:world:onet"}],
     "distinctions": [{"role": "role:world:researcher", "difference": "Coordinators run the protocol; researchers design and lead the study."}]},
]

# Each record breaks one rule; tests/run_tests.py expects every one to be caught.
INVALID = {
    "zz": [
        {"id": "place:zz", "type": "place", "name": "Testland", "level": "country"},
        {"id": "source:zz:act", "type": "source", "name": "Act", "url": "https://example.org/a", "tier": "primary",
         "kind": "statute", "retrieved": "2026-12-01"},
        # missing issuer, unknown field
        {"id": "credential:zz:x", "type": "credential", "name": "X", "place": "place:zz", "kind": "license", "issuer": "issuer:zz:missing",
         "checked": "2026-12-01", "sources": [{"source": "source:zz:act"}], "color": "blue"},
        # substance that is not a lowercase slug
        {"id": "rule:zz:bad-substance", "type": "rule", "name": "Bad", "place": "place:zz", "citation": "X", "kind": "statute",
         "status": "in_force", "substances": ["Coffee Beans"], "checked": "2026-12-01", "sources": [{"source": "source:zz:act"}]},
        # negative amount, lowercase currency
        {"id": "fee:zz:x", "type": "fee", "name": "X fee", "place": "place:zz", "for": "credential:zz:x", "stage": "application",
         "amount": -5, "currency": "usd", "checked": "2026-12-01", "sources": [{"source": "source:zz:act"}]},
        # id prefix does not match type; issuer points at a credential
        {"id": "route:zz:y", "type": "credential", "name": "Wrong prefix", "place": "place:zz", "kind": "license",
         "issuer": "credential:zz:x", "checked": "2026-12-01", "sources": [{"source": "source:zz:act"}]},
        # a route that names neither a credential nor a role; a support with nothing to point at
        {"id": "route:zz:nowhere", "type": "route", "name": "Nowhere", "place": "place:zz", "kind": "typical",
         "steps": [{"requirement": "requirement:zz:none", "order": 1}], "checked": "2026-12-01", "sources": [{"source": "source:zz:act"}],
         "supports": [{"label": "empty"}]},
        # a distinction that points at a credential instead of a role
        {"id": "role:zz:mixed-up", "type": "role", "name": "Mixed up", "place": "place:zz", "field": "research", "summary": "X.",
         "checked": "2026-12-01", "sources": [{"source": "source:zz:act"}],
         "distinctions": [{"role": "credential:zz:x", "difference": "Not a role."}]},
        # an acronym with no term record behind it
        {"id": "role:zz:jargon", "type": "role", "name": "Jargon", "place": "place:zz", "field": "research",
         "summary": "Needs a QQX license.", "checked": "2026-12-01", "sources": [{"source": "source:zz:act"}]},
        # a state's record filed in the national folder
        {"id": "place:zz-north", "type": "place", "name": "North", "level": "state", "parent": "place:zz"},
    ],
    "": [
        # a file sitting at the top of records/, outside any place folder
        {"id": "place:yy", "type": "place", "name": "Stray", "level": "country"},
    ],
}

if __name__ == "__main__":
    for folder, records in VALID.items():
        by_file = defaultdict(list)
        for r in records:
            by_file["place.json" if r["type"] == "place" else r["type"] + "s.json"].append(r)
        for name, group in by_file.items():
            dump(os.path.join(HERE, "fixtures", "valid", folder, name), group)
    for folder, records in INVALID.items():
        dump(os.path.join(HERE, "fixtures", "invalid", folder, "bad.json"), records)
    print("fixtures written")
