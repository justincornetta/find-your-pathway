#!/usr/bin/env python3
"""Run: python3 library/kb/tests/run_tests.py"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import validate_kb  # noqa: E402


def run(folder, today="2026-12-02"):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = validate_kb.main(["--records", os.path.join(HERE, "fixtures", folder), "--today", today])
    return code, out.getvalue()


def expect(cond, label, failures):
    print(("ok    " if cond else "FAIL  ") + label)
    if not cond:
        failures.append(label)


def main():
    failures = []

    code, out = run("valid")
    expect(code == 0, "valid fixture passes", failures)
    expect("ERROR" not in out, "valid fixture has no errors", failures)
    expect("rule:zz-test:2027-amendments: proposed" in out, "proposed rule is flagged", failures)
    expect("DUE    credential:zz-test:lc: rule change pending" in out, "credential governed by a pending rule is watched", failures)
    expect("DUE    credential:zz-test:facilitator: re-check due" in out, "psychedelic record goes stale after 30 days", failures)
    expect("credential:zz-test:lc: re-check due" not in out, "licensing record stays fresh inside 365 days", failures)

    code, out = run("valid", today="2027-02-15")
    expect("opening:zz-test:clinic: posting closed" in out, "closed opening is flagged", failures)

    code, out = run("invalid")
    expect(code == 1, "invalid fixture fails", failures)
    for needle, label in [
        ("issuer:zz:missing does not exist", "missing reference"),
        ("unknown field 'color'", "unknown field"),
        ("add a primary or official copy", "mirror-only citation"),
        ("below minimum 0", "negative fee"),
        ("'usd' does not match", "currency code"),
        ("should start with 'credential:'", "id prefix"),
        ("is a credential, expected", "wrong reference type"),
    ]:
        expect(needle in out, f"catches {label}", failures)

    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
