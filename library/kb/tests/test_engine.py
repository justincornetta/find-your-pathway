"""Engine tests: one check per rule in "how the engine builds a route", on invented places (zz).
Called from run_tests.py; real data changes can't break these."""
import engine

TODAY = "2026-12-08"


def S(i, url="https://example.org"):
    return {"id": i, "type": "source", "name": i, "url": url, "tier": "primary"}


def rec(i, **kw):
    t = i.split(":")[0]
    d = {"id": i, "type": t, "name": kw.pop("name", i), "place": kw.pop("place", "place:zz"),
         "checked": kw.pop("checked", "2026-12-01"), "sources": [{"source": "source:zz:s"}]}
    d.update(kw)
    return d


def kb():
    recs = [
        {"id": "place:world", "type": "place", "name": "World", "level": "world"},
        {"id": "place:zz", "type": "place", "name": "Zedland", "level": "country", "parent": "place:world"},
        {"id": "place:zz-n", "type": "place", "name": "North Zed", "level": "state", "parent": "place:zz"},
        {"id": "place:zz-e", "type": "place", "name": "East Zed", "level": "state", "parent": "place:zz"},
        S("source:zz:s"),
        rec("role:world:helper", place="place:world", field="clinical", licensed=True, related=["role:world:aide"]),
        rec("role:world:aide", place="place:world", field="clinical"),
        rec("requirement:world:bachelors", place="place:world", kind="degree", name="Bachelor's degree in psychology"),
        rec("requirement:world:masters", place="place:world", kind="degree", name="Master's degree in counseling"),
        rec("requirement:world:hours", place="place:world", kind="supervised_hours", name="Supervised practice"),
        rec("requirement:world:license", place="place:world", kind="holds_credential", name="License where you practice"),
        rec("requirement:zz:exam", kind="exam", name="Zed exam", refs=["exam:zz:x"]),
        rec("requirement:zz:course", kind="training_program", name="Course", quantity={"value": 6, "unit": "months"}),
        rec("requirement:zz:intern", kind="practicum", name="Internship", quantity={"value": 12, "unit": "months"}),
        rec("requirement:zz-n:hours", place="place:zz-n", kind="supervised_hours", name="2,000 hours",
            quantity={"value": 2000, "unit": "hours", "cap": {"value": 40, "per": "week"}}),
        rec("requirement:zz:any-license", kind="holds_credential", name="Hold a nursing or counseling license",
            anyOf=["credential:zz:nurse", "credential:zz:counselor"]),
        rec("exam:zz:x", kind="national"),
        rec("credential:zz:nurse"), rec("credential:zz:counselor"),
        rec("credential:zz-n:helper", place="place:zz-n"),
        rec("route:world:helper-typical", place="place:world", kind="typical", role="role:world:helper", steps=[
            {"order": 1, "requirement": "requirement:world:bachelors"},
            {"order": 2, "requirement": "requirement:world:masters"},
            {"order": 3, "requirement": "requirement:world:hours"},
            {"order": 4, "requirement": "requirement:world:license"}]),
        rec("route:zz-n:helper", place="place:zz-n", kind="original", role="role:world:helper",
            credential="credential:zz-n:helper", fees=["fee:zz-n:app", "fee:zz-n:renew"], steps=[
                {"order": 1, "requirement": "requirement:world:masters"},
                {"order": 2, "requirement": "requirement:zz:exam"},
                {"order": 3, "requirement": "requirement:zz-n:hours"}]),
        rec("route:zz:helper-endorse", kind="endorsement", role="role:world:helper", from_=None,
            steps=[{"order": 1, "requirement": "requirement:zz:exam"}]),
        rec("route:zz:helper-waiver", kind="waiver", role="role:world:helper", summary="For veterans",
            steps=[{"order": 1, "requirement": "requirement:zz:exam"}]),
        rec("fee:zz-n:app", place="place:zz-n", stage="application", amount=100, currency="USD", per="once",
            **{"for": "credential:zz-n:helper"}, waivedIf="You are a veteran"),
        rec("fee:zz-n:renew", place="place:zz-n", stage="renewal", amount=50, currency="USD", per="year",
            **{"for": "credential:zz-n:helper"}),
        rec("fee:zz:exam-m", stage="exam", amount=200, currency="USD", per="attempt", audience="member",
            **{"for": "exam:zz:x"}),
        rec("fee:zz:exam-n", stage="exam", amount=300, currency="USD", per="attempt", audience="nonmember",
            **{"for": "exam:zz:x"}),
        rec("question:zz-n:license-fees", place="place:zz-n", status="open", about=["credential:zz-n:helper"],
            name="What does the license cost to renew?", askOf="issuer:zz-n:board"),
        rec("organization:zz-n:clinic", place="place:zz-n", kind="clinic", psychedelic=True,
            relatedTo=["role:world:helper"], role="Runs trials"),
        # second role: same-time steps and an any-of step
        rec("role:world:aide2", place="place:world", field="research"),
        rec("route:zz:aide2", kind="typical", role="role:world:aide2", steps=[
            {"order": 1, "requirement": "requirement:zz:course"},
            {"order": 1, "requirement": "requirement:zz:intern"},
            {"order": 2, "requirement": "requirement:zz:any-license"}]),
    ]
    for r in recs:  # 'from' is a Python keyword: set it here
        if r["id"] == "route:zz:helper-endorse":
            r.pop("from_")
            r["from"] = ["credential:zz:counselor"]
    return {"records": {r["id"]: r for r in recs}, "recheck": {"days": {"fee": 90, "psychedelic": 30}},
            "oppsChecked": {"asOf": TODAY, "places": ["zz", "zz-n", "zz-e"]}}


def step(b, rid):
    return next(s for s in b["steps"] if s["record"] == rid)


def run(expect, failures):
    K = kb()
    b = engine.breakdown(K, "helper", "zz-n", degrees=[("bachelors", "psychology")], today=TODAY)
    ids = [s["record"] for s in b["steps"]]
    expect("requirement:zz:exam" in ids and "requirement:world:license" not in ids,
           "engine: the place's own license route replaces the general license step", failures)
    expect("requirement:world:hours" not in ids and "requirement:zz-n:hours" in ids,
           "engine: the place's own hours replace the general hours step", failures)
    expect(step(b, "requirement:world:bachelors")["status"] == "done", "engine: a matching degree marks the step done", failures)
    expect(step(b, "requirement:world:masters")["status"] == "open", "engine: a bachelor's doesn't meet a master's step", failures)
    expect([r["record"] for r in b["hiddenRoutes"]] == ["route:zz:helper-endorse"],
           "engine: a route needing a credential they don't hold is hidden", failures)
    b2 = engine.breakdown(K, "helper", "zz-n", holds=["credential:zz:counselor"], today=TODAY)
    expect(any(r["record"] == "route:zz:helper-endorse" for r in b2["otherRoutes"]),
           "engine: holding the credential unlocks the shortcut route", failures)
    f = b["totals"]["fees"]
    expect(f["atLeast"] == {"USD": {"low": 300, "high": 400}}, "engine: member and non-member prices total as a range", failures)
    expect(any(x["record"] == "fee:zz-n:renew" for x in f["ongoing"]) and all(x["record"] != "fee:zz-n:renew" for x in f["oneTime"]),
           "engine: renewal fees are ongoing, not one-time", failures)
    expect(len(f["unpublished"]) == 1, "engine: an unpublished fee is flagged, not guessed", failures)
    expect(any(x["waivedIf"] for x in f["oneTime"]) and f["atLeast"]["USD"]["low"] == 300,
           "engine: a fee waiver is shown but not applied", failures)
    expect([w["record"] for w in b["waivers"]] == ["route:zz:helper-waiver"], "engine: waiver routes are shown, never applied", failures)
    t = b["totals"]["time"]
    expect(abs(t["lowMonths"] - 2000 / (40 * 52 / 12)) < 0.2, "engine: capped hours become a minimum time", failures)
    expect("requirement:world:masters" in t["notCounted"], "engine: a degree with no length and no typical time is not counted", failures)
    expect(step(b, "requirement:world:masters")["opportunities"] == [] and
           any("organization:zz-n:clinic" in s["opportunities"] for s in b["steps"]),
           "engine: a clinic sits beside a practice step, not a degree", failures)
    expect(b["opportunities"]["show"][0]["tier"] == 1, "engine: an opportunity naming the role is tier 1", failures)
    c = engine.breakdown(K, "helper", "zz", today=TODAY)
    expect(any(o["record"] == "organization:zz-n:clinic" for o in c["opportunities"]["all"])
           and any(n["kind"] == "opportunities_by_state" for n in c["notes"]),
           "engine: a country with states gathers their opportunities and says so", failures)

    a = engine.breakdown(K, "aide2", "zz", holds=["credential:zz:nurse"], today=TODAY)
    expect(step(a, "requirement:zz:any-license")["status"] == "done", "engine: any one of several options meets a step", failures)
    expect(a["totals"]["time"]["lowMonths"] == 12, "engine: same-time steps count once, at the longest", failures)
    a2 = engine.breakdown(K, "aide2", "zz", today=TODAY)
    expect(a2["totals"]["time"]["lowMonths"] == 12 and step(a2, "requirement:zz:any-license")["status"] == "open",
           "engine: an unmet any-of step stays open", failures)

    e = engine.breakdown(K, "helper", "zz-e", today=TODAY)
    expect(any(n["kind"] == "no_opportunities" for n in e["notes"]), "engine: a researched place with no programs says so", failures)
    u = engine.breakdown(K, "helper", "zz-w", today=TODAY)
    expect(any(n["kind"] == "unbuilt" for n in u["notes"]) and u["place"]["record"] == "place:zz",
           "engine: an unbuilt place falls back to its country and says so", failures)
    K2 = kb()
    R2 = K2["records"]
    R2["source:zz:s"]["tier"] = "primary"
    R2["requirement:world:masters"]["typicalTime"] = [
        {"low": 2, "high": 3, "unit": "years", "places": ["place:zz-n"], "sources": [{"source": "source:zz:s"}]},
        {"low": 1, "high": 2, "unit": "years", "sources": [{"source": "source:zz:s"}]}]
    R2["requirement:world:hours"]["quantity"] = {"value": 2087, "unit": "hours"}
    n = engine.breakdown(K2, "helper", "zz-n", today=TODAY)
    st = step(n, "requirement:world:masters")["time"]
    expect((st["low"], st["high"]) == (24, 36), "engine: the deepest place's typical time wins", failures)
    e2 = engine.breakdown(K2, "helper", "zz-e", today=TODAY)
    st = step(e2, "requirement:world:masters")["time"]
    expect((st["low"], st["high"]) == (12, 24), "engine: the default typical time applies elsewhere", failures)
    h = step(e2, "requirement:world:hours")["time"]
    expect((h["low"], h["high"]) == (12, 24) and h["basis"] == "hours", "engine: hours with no weekly limit become full- to half-time years", failures)
    expect(engine.about(48, 48) == "about 4 years" and engine.about(66, 90) == "about 5.5–7.5 years",
           "engine: totals read 'about X years' or 'about X–Y years'", failures)
    expect(engine.lowest_degree_level("A bachelor's for entry roles; a master's or PhD for research roles.") == "bachelors",
           "engine: a degree step with no level in its name takes the entry level its summary names", failures)
    expect(engine._time({"kind": "skill"}) == {"alongside": True} and engine._time({"kind": "position"}) == {"varies": True},
           "engine: skills count as alongside other steps; a job with no length is not counted", failures)
    K3 = kb()
    R3 = K3["records"]
    R3["projecttype:world:shifts"] = rec("projecttype:world:shifts", place="place:world", name="Supervised shifts",
                                         satisfies=["requirement:world:hours"], does="Take supervised shifts.",
                                         supplies=["project", "organization"])
    R3["projecttype:world:other"] = rec("projecttype:world:other", place="place:world", name="Something else",
                                        satisfies=["requirement:world:none"], does="x", supplies=["self"])
    R3["organization:zz-e:line"] = rec("organization:zz-e:line", place="place:zz-e", kind="network", psychedelic=False,
                                       offers=["projecttype:world:shifts"], name="Support line")
    R3["organization:zz-e:club"] = rec("organization:zz-e:club", place="place:zz-e", kind="network", psychedelic=False,
                                       offers=["projecttype:world:other"], name="Club")
    w = engine.breakdown(K3, "helper", "zz-e", today=TODAY)
    hs = step(w, "requirement:world:hours")
    expect(hs["projectTypes"] == ["projecttype:world:shifts"] and "projecttype:world:shifts" in w["projectTypes"],
           "engine: a step names the project types that satisfy it", failures)
    expect("organization:zz-e:line" in hs["opportunities"],
           "engine: an organization that offers a step's project type goes on that step, psychedelic or not", failures)
    expect(not any(o["record"] == "organization:zz-e:club" for o in w["opportunities"]["all"]),
           "engine: a non-psychedelic organization appears only when it offers something the route needs", failures)
    R3["place:yy"] = {"id": "place:yy", "type": "place", "name": "Yland", "level": "country", "parent": "place:world"}
    R3["organization:yy:intl"] = rec("organization:yy:intl", place="place:yy", kind="network", psychedelic=True,
                                     offers=["projecttype:world:shifts"], serves=["place:world"], name="A international line")
    R3["organization:yy:home"] = rec("organization:yy:home", place="place:yy", kind="network", psychedelic=True,
                                     offers=["projecttype:world:shifts"], name="Yland-only line")
    v = engine.breakdown(K3, "helper", "zz-e", today=TODAY)
    ids = [o["record"] for o in v["opportunities"]["all"]]
    expect("organization:yy:intl" in ids and ids.index("organization:yy:intl") > ids.index("organization:zz-e:line")
           and [o for o in v["opportunities"]["all"] if o["record"] == "organization:yy:intl"][0]["fromElsewhere"]
           and "organization:yy:home" not in ids and not any(n["kind"] == "opportunities_by_state" for n in v["notes"]),
           "engine: an organization that serves a place shows there after local ones, marked as from elsewhere", failures)
    del R3["organization:yy:intl"], R3["organization:yy:home"], R3["place:yy"]
    del R3["organization:zz-e:line"]
    w2 = engine.breakdown(K3, "helper", "zz-e", today=TODAY)
    expect("What counts: Supervised shifts." in engine.to_markdown(w2),
           "engine: a step with nowhere to do it says what counts and who supplies it", failures)
    m = engine.to_markdown(b)
    expect("[no source]" not in m and "## Sources" in m, "engine: every printed line cites a source", failures)

    # School costs: tuition for the step's level in the deepest place, times its typical length; never in the fee total.
    K4 = kb(); R4 = K4["records"]
    R4["requirement:world:bachelors"].update(tuitionLevel=["bachelors"], typicalTime=[{"low": 4, "high": 4, "unit": "years", "sources": [{"source": "source:zz:s"}]}])
    R4["requirement:world:masters"].update(tuitionLevel=["professional"])
    R4["tuition:zz:bachelors"] = rec("tuition:zz:bachelors", level="bachelors", low=1000, high=3000, currency="USD", per="year", year="2025-26", basis="Public to private.")
    sc = engine.breakdown(K4, "helper", "zz-n", today=TODAY)["totals"]
    expect(sc["school"]["about"] == {"USD": {"low": 4000, "high": 12000}}
           and [x["record"] for x in sc["school"]["missing"]] == ["requirement:world:masters"]
           and sc["fees"]["atLeast"] == engine.breakdown(K, "helper", "zz-n", today=TODAY)["totals"]["fees"]["atLeast"],
           "engine: school costs come from tuition by level times typical length, unrecorded levels are listed, fees are unchanged", failures)

    # A place's own degree replaces general degree steps at its level or above; its own licensing exam
    # replaces general exams, but a jurisprudence test alone does not.
    K5 = kb(); R5 = K5["records"]
    for i, lv in (("requirement:world:bachelors", ["bachelors"]), ("requirement:world:masters", ["graduate"])):
        R5[i]["tuitionLevel"] = lv
    R5["requirement:zz-e:diploma"] = rec("requirement:zz-e:diploma", place="place:zz-e", kind="degree", name="State diploma", tuitionLevel=["bachelors"])
    R5["requirement:zz-e:law"] = rec("requirement:zz-e:law", place="place:zz-e", kind="exam", name="Jurisprudence exam")
    R5["requirement:zz:exam"]["name"] = "Zed licensing exam"
    R5["requirement:world:natl"] = rec("requirement:world:natl", place="place:world", kind="exam", name="National exam")
    R5["route:world:helper-typical"]["steps"].insert(3, {"order": 3, "requirement": "requirement:world:natl"})
    R5["route:zz-e:helper"] = rec("route:zz-e:helper", place="place:zz-e", kind="original", role="role:world:helper", steps=[
        {"order": 1, "requirement": "requirement:zz-e:diploma"}, {"order": 2, "requirement": "requirement:zz-e:law"}])
    ids5 = [s["record"] for s in engine.breakdown(K5, "helper", "zz-e", today=TODAY)["steps"]]
    expect("requirement:zz-e:diploma" in ids5 and "requirement:world:bachelors" not in ids5 and "requirement:world:masters" not in ids5,
           "engine: a place's own degree replaces general degree steps at its level or above", failures)
    expect("requirement:world:natl" in ids5, "engine: a jurisprudence exam alone doesn't replace a general licensing exam", failures)
    ids6 = [s["record"] for s in engine.breakdown(K5, "helper", "zz-n", today=TODAY)["steps"]]
    expect("requirement:zz:exam" in ids6 and "requirement:world:natl" not in ids6,
           "engine: a place's own licensing exam replaces the general exam", failures)
    # A role that builds on another role's license uses that role's local license route.
    R5["role:world:aide"]["licenseVia"] = ["role:world:helper"]
    R5["route:world:aide-typical"] = rec("route:world:aide-typical", place="place:world", kind="typical", role="role:world:aide",
                                         steps=[{"order": 1, "requirement": "requirement:world:license"}])
    via = engine.breakdown(K5, "aide", "zz-n", today=TODAY)
    expect([r["record"] for r in via["routes"]] == ["route:world:aide-typical", "route:zz-n:helper"],
           "engine: a role that builds on another role's license uses that role's local license route", failures)

    # Support beside the route: funding on the steps it pays for, IPN programs, practice notes, outlook.
    K6 = kb(); R6 = K6["records"]
    R6["requirement:world:bachelors"]["tuitionLevel"] = ["bachelors"]
    R6["funding:zz:grant"] = rec("funding:zz:grant", kind="grant", url="https://example.org/g", covers="Pays.", levels=["bachelors"])
    R6["funding:zz:nurse-only"] = rec("funding:zz:nurse-only", kind="loan_repayment", url="https://example.org/n", covers="Repays.", roles=["role:world:aide"])
    R6["funding:zz:route"] = rec("funding:zz:route", kind="loan_forgiveness", url="https://example.org/r", covers="Forgives.", fields=["clinical"])
    R6["funding:zz-e:elsewhere"] = rec("funding:zz-e:elsewhere", place="place:zz-e", kind="grant", url="https://example.org/e", covers="Other state.")
    R6["program:world:seminar"] = rec("program:world:seminar", place="place:world", kind="seminar", status="live", url="https://example.org/s", does="Talks.")
    R6["program:world:planned"] = rec("program:world:planned", place="place:world", kind="mentorship", status="planned", url="https://example.org/m", does="Mentors.", stepKinds=["publication"])
    R6["practice:zz:scope"] = rec("practice:zz:scope", topic="scope", summary="Scope.", licensed=False)
    R6["practice:zz:records"] = rec("practice:zz:records", topic="records", summary="Records.", licensed=True)
    R6["signal:zz:news"] = rec("signal:zz:news", summary="News.", date="2026-11-01", fields=["clinical"])
    R6["role:world:helper"]["outlook"] = {"psychedelicWork": "established", "why": "Because.",
                                          "growth": {"code": "1", "title": "Helpers", "percent": 5.5, "years": "2025–35", "sources": [{"source": "source:zz:s"}]}}
    b6 = engine.breakdown(K6, "helper", "zz-n", today=TODAY)
    bach = step(b6, "requirement:world:bachelors")["order"]
    expect([(x["record"], x["steps"]) for x in b6["funding"]] == [("funding:zz:grant", [bach]), ("funding:zz:route", [])],
           "engine: funding shows on the degree steps it pays for, applies route-wide without selectors, and keeps to the role and place", failures)
    expect([x["record"] for x in b6["ipn"]] == ["program:world:seminar"],
           "engine: an IPN program with step selectors that match no open step is left out", failures)
    expect([x["record"] for x in b6["practice"]] == ["practice:zz:records"],
           "engine: practice notes follow whether the role is licensed", failures)
    expect(b6["outlook"]["psychedelicWork"] == "established" and b6["outlook"]["growth"]["percent"] == 5.5
           and b6["outlook"]["growth"]["sources"][0]["id"] == "source:zz:s" and [x["record"] for x in b6["outlook"]["signals"]] == ["signal:zz:news"],
           "engine: outlook carries the role's growth with its source and the field's signals", failures)
