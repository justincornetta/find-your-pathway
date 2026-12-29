"""Funding watch: pages are read from saved copies in a temporary knowledge base, never from the web."""
import contextlib, io, json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools", "connect"))
import funding_watch as fw  # noqa: E402


def run(expect, failures):
    tmp = tempfile.mkdtemp()
    try:
        kb, pages = os.path.join(tmp, "kb"), os.path.join(tmp, "pages")
        os.makedirs(os.path.join(kb, "records", "zz")); os.makedirs(pages)
        rec = {"id": "funding:zz:grant", "type": "funding", "name": "Zed grant", "place": "place:zz", "kind": "grant",
               "url": "https://example.org/grant", "covers": "Pays.", "amount": {"high": 7395, "currency": "USD", "per": "year"},
               "sources": [{"source": "source:zz:s"}], "checked": "2026-12-01"}
        path = os.path.join(kb, "records", "zz", "funding.json")
        json.dump([rec], open(path, "w"))
        fw.KB, fw.REVIEW = kb, os.path.join(kb, "review")
        fw.QUEUE, fw.SNAP, fw.REPORT = (os.path.join(fw.REVIEW, n) for n in ("funding-queue.json", "funding-snapshots.json", "FUNDING-REVIEW.md"))
        page = os.path.join(pages, "funding_zz_grant.html")
        def call(*argv):
            with contextlib.redirect_stdout(io.StringIO()):
                fw.main(["--today", "2026-12-23", *argv])
        queue = lambda: [q for q in json.load(open(fw.QUEUE)) if q["status"] == "open"]

        PAD = " Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid. Grants help students pay for college and do not have to be repaid."
        open(page, "w").write("<p>The maximum award is $7,395 for 2026–27. Apply by June 30, 2027." + PAD + "</p>")
        call("check", "--offline", pages)
        expect(queue() == [] and "funding:zz:grant" in json.load(open(fw.SNAP)),
               "funding watch: a page that matches its record sets a baseline and opens nothing", failures)
        call("check", "--offline", pages)
        expect(queue() == [], "funding watch: an unchanged page opens nothing", failures)

        open(page, "w").write("<p>The maximum award is $7,500 for 2027–28. Apply by June 30, 2028." + PAD + "</p>")
        call("check", "--offline", pages)
        kinds = sorted(q["kind"] for q in queue())
        changed = next((q for q in queue() if q["kind"] == "figures_changed"), {})
        expect(kinds == ["amount_missing", "figures_changed"] and "$7,500" in changed["detail"]["money"]["added"],
               "funding watch: a new amount and date open review items naming what changed", failures)
        call("check", "--offline", pages)
        expect(len(queue()) == 2, "funding watch: a second check does not repeat open items", failures)

        item = queue()[0]["item"]
        call("hold", item)
        expect(json.load(open(path))[0].get("held") is True and len(queue()) == 1,
               "funding watch: hold hides the record from members", failures)
        rec2 = json.load(open(path)); rec2[0]["amount"]["high"] = 7500; json.dump(rec2, open(path, "w"))
        call("approve", queue()[0]["item"])
        r = json.load(open(path))[0]
        expect("held" not in r and r["checked"] == "2026-12-23" and queue() == [] and "$7,500" in json.load(open(fw.SNAP))["funding:zz:grant"]["facts"]["money"],
               "funding watch: approve clears the hold, dates the check and takes the page as the new baseline", failures)

        os.remove(page)
        call("check", "--offline", pages)
        expect([q["kind"] for q in queue()] == ["unreachable"], "funding watch: a page that will not load is flagged", failures)

        open(page, "w").write("<html><script>app()</script><div id=root></div></html>")
        call("check", "--offline", pages)
        expect(sorted(q["kind"] for q in queue()) == ["needs_browser", "unreachable"],
               "funding watch: a page that builds itself with scripts is flagged for a browser check", failures)
        open(os.path.join(pages, "funding_zz_grant.txt"), "w").write("The maximum award is $7,500 for 2027–28. Apply by June 30, 2028." + PAD)
        before = len(queue())
        call("check", "--pages", pages)
        expect(len(queue()) == before, "funding watch: text saved from a browser is read in place of the page", failures)
        draft = os.path.join(tmp, "draft.json")
        json.dump({"id": "funding:zz:new", "name": "New fund", "place": "place:zz", "kind": "scholarship", "url": "https://example.org/n",
                   "covers": "Pays.", "sources": [{"source": "source:zz:s"}]}, open(draft, "w"))
        call("draft", draft)
        new = [x for x in json.load(open(path)) if x["id"] == "funding:zz:new"]
        expect(new and new[0]["held"] is True and any(q["kind"] == "new" for q in queue()),
               "funding watch: a research draft goes in held, with a review item", failures)
        expect("New fund" in open(fw.REPORT).read(), "funding watch: the review page lists open items", failures)
    finally:
        shutil.rmtree(tmp)
