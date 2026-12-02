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


fee = rec("fee:zz-test:lc-application", name="LC application fee", stage="application", amount=100, currency="USD", per="once")
fee["for"] = "credential:zz-test:lc"

VALID = [
    {"id": "place:zz", "type": "place", "name": "Testland (fixture)", "level": "country"},
    {"id": P, "type": "place", "name": "Test State (fixture)", "level": "state", "parent": "place:zz"},
    {"id": "source:zz-test:rules", "type": "source", "name": "Test State Counselor Rules (fixture)", "url": "https://example.org/rules",
     "tier": "primary", "kind": "regulation", "retrieved": "2026-12-01", "place": P, "watch": "https://example.org/rulemaking"},
    {"id": "source:zz-test:mirror", "type": "source", "name": "Mirror of the rules (fixture)", "url": "https://example.org/mirror",
     "tier": "secondary", "kind": "regulation", "retrieved": "2026-12-01"},
    {"id": "source:zz-test:posting", "type": "source", "name": "Sample posting (fixture)", "url": "https://example.org/job",
     "tier": "primary", "kind": "posting", "retrieved": "2026-12-01"},
    rec("issuer:zz-test:board", name="Test Counseling Board", kind="board", url="https://example.org/board"),
    rec("issuer:zz-test:committee", name="Test Addiction Committee", kind="committee", parent="issuer:zz-test:board"),
    rec("rule:zz-test:counselor-act", name="Test Counselor Act", citation="T.S.A. 1:1", kind="statute", status="in_force",
        governs=["credential:zz-test:lc"]),
    rec("rule:zz-test:2027-amendments", name="Proposed amendments", citation="T.A.C. 2:2", kind="regulation", status="proposed",
        governs=["credential:zz-test:lc"], effective="2027-06-01"),
    rec("credential:zz-test:lc", name="Licensed Counselor", abbrev="LC", kind="license", issuer="issuer:zz-test:board", independent=True,
        renewal={"periodMonths": 24, "ce": {"value": 40, "unit": "hours"}}, codes={"soc": "21-1018"}, rules=["rule:zz-test:counselor-act"],
        sources=[{"source": "source:zz-test:rules", "locator": "section 1"}, {"source": "source:zz-test:mirror"}]),
    rec("credential:zz-test:facilitator", name="Test Facilitator", kind="license", issuer="issuer:zz-test:committee",
        psychedelic=True, checked="2026-10-01"),
    rec("exam:zz-test:counselor-exam", name="Counselor Exam", administrator="organization:zz-test:exam-co",
        acceptedFor=["credential:zz-test:lc"]),
    rec("organization:zz-test:exam-co", name="Exam Co", kind="exam_vendor", url="https://example.org/exam"),
    rec("requirement:zz-test:degree", name="Master's degree", kind="degree", summary="A counseling master's of 60 credits.",
        quantity={"value": 60, "unit": "credits"}),
    rec("requirement:zz-test:hours", name="Supervised hours", kind="supervised_hours",
        summary="3,000 supervised hours over at least two years.",
        quantity={"value": 3000, "unit": "hours", "cap": {"value": 1500, "per": "year"}, "minimumSpan": {"value": 2, "unit": "years"}}),
    rec("requirement:zz-test:exam", name="Pass the exam", kind="exam", summary="Pass the counselor exam.",
        refs=["exam:zz-test:counselor-exam"]),
    rec("route:zz-test:lc-original", name="LC by original application", credential="credential:zz-test:lc", kind="original",
        steps=[{"requirement": "requirement:zz-test:degree", "order": 1},
               {"requirement": "requirement:zz-test:hours", "order": 2},
               {"requirement": "requirement:zz-test:exam", "order": 2}],
        fees=["fee:zz-test:lc-application"]),
    fee,
    rec("standard:zz-test:ethics", name="Test Code of Ethics", kind="ethics_code", publisher="organization:zz-test:exam-co",
        binding=True, appliesTo=["credential:zz-test:lc"]),
    rec("labor:zz-test:lc-median", name="Counselor median wage", codes={"soc": "21-1018"}, measure="median_wage", value=60000,
        unit="per_year", currency="USD", period="May 2025", nextRelease="2027-04-01"),
    rec("opening:zz-test:clinic", name="Counselor, Test Clinic", employer="Test Clinic", url="https://example.org/job", status="open",
        closes="2027-01-31", asks=["credential:zz-test:lc"], sources=[{"source": "source:zz-test:posting"}]),
    rec("question:zz-test:shared-hours", name="Do the same hours count toward both licenses?", about=["requirement:zz-test:hours"],
        status="open", askOf="issuer:zz-test:board"),
]

# Each record breaks one rule; tests/run_tests.py expects every one to be caught.
INVALID = [
    {"id": "place:zz", "type": "place", "name": "Testland", "level": "country"},
    {"id": "source:zz:mirror", "type": "source", "name": "Mirror", "url": "https://example.org/m", "tier": "secondary",
     "kind": "regulation", "retrieved": "2026-12-01"},
    # missing issuer, unknown field, cites only a mirror
    {"id": "credential:zz:x", "type": "credential", "name": "X", "place": "place:zz", "kind": "license", "issuer": "issuer:zz:missing",
     "checked": "2026-12-01", "sources": [{"source": "source:zz:mirror"}], "color": "blue"},
    # negative amount, lowercase currency
    {"id": "fee:zz:x", "type": "fee", "name": "X fee", "place": "place:zz", "for": "credential:zz:x", "stage": "application",
     "amount": -5, "currency": "usd", "checked": "2026-12-01", "sources": [{"source": "source:zz:mirror"}]},
    # id prefix does not match type; issuer points at a credential
    {"id": "route:zz:y", "type": "credential", "name": "Wrong prefix", "place": "place:zz", "kind": "license",
     "issuer": "credential:zz:x", "checked": "2026-12-01", "sources": [{"source": "source:zz:mirror"}]},
]

if __name__ == "__main__":
    by_file = defaultdict(list)
    for r in VALID:
        by_file["places.json" if r["type"] == "place" else r["type"] + "s.json"].append(r)
    for name, records in by_file.items():
        dump(os.path.join(HERE, "fixtures", "valid", "zz-test", name), records)
    dump(os.path.join(HERE, "fixtures", "invalid", "bad.json"), INVALID)
    print("fixtures written")
