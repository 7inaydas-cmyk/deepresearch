"""Offline tests for integrations/claude-code/save_run.py: the model audit and the
draft .md it writes beside each saved run. No key, no network, standard library only.

Run:  python3 tests/claude-code/test_save_run.py

The draft exists because the session used to copy every number into the .md by hand,
after each run; copying is mechanical, so the script does it and the session keeps only
the judgement (the answer, and which untraceable statements to strike).
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "..", "integrations", "claude-code", "save_run.py")
spec = importlib.util.spec_from_file_location("save_run", SRC)
save_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(save_run)

ROUTING = {"orchestrator": {"model": "claude-opus-5-5", "effort": "xhigh"},
           "researcher": {"model": "claude-haiku-5-5", "effort": "high"}}

RESULT = {
    "question": "Does a test question get a draft report?",
    "depth": "standard",
    "answerFirst": "Yes, on this evidence.",
    "hingeNumber": "One number.",
    "strongestArgumentAgainst": "It might not.",
    "citationAudit": {"citationAccuracy": 64, "scope": "full verification pool (25 claims)",
                      "citationAccuracySurvivorsOnly": 90, "supported": 16, "partial": 2,
                      "unsupported": 7, "unreachable": 0, "demotedBySurvivingPanel": 1,
                      "restatedToSupported": 1},
    "citationPartials": [{"claim": "A claim | with a pipe", "url": "https://example.org/a"}],
    "processCritique": {"untraceableCount": 2, "criticsReturned": 2, "criticsRequested": 2,
                        "untraceableVerbatim": ["An invented sentence.", "Another one."]},
    "coverage": [{"subQuestion": "1. Answered one", "status": "answered"},
                 {"subQuestion": "2. The register question", "status": "unanswered"},
                 {"subQuestion": "3. A killed one", "status": "killed-in-verification"}],
    "rescue": {"targeted": 1, "sourcesAdded": 2, "claimsSaved": 0},
    "hypothesisVerdicts": [{"hypothesisNumber": 1, "hypothesis": "H1 holds", "verdict": "surviving"}],
    "contradictions": [{"a": 1}],
    "stats": {"modelRouting": ROUTING, "confirmed": 10, "killed": 15,
              "claimsDroppedBeforeVerify": 4, "sourceTiers": {"T1": 1, "T3": 9}},
}

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print("  ok   " + name)
    else:
        failed += 1
        print("  FAIL " + name + ((": " + detail) if detail else ""))


def make_transcripts(folder):
    """Two agents, each on its role's model and effort: the audit should read clean."""
    os.makedirs(folder)
    for aid, label, model, effort in (("a1", "synthesize", "claude-opus-5-5", "xhigh"),
                                      ("a2", "extract:1", "claude-haiku-5-5", "high")):
        with open(os.path.join(folder, "agent-%s.jsonl" % aid), "w", encoding="utf-8") as f:
            f.write(json.dumps({"type": "api-request", "params": {"model": model, "output_config": {"effort": effort}}}) + "\n")
            f.write(json.dumps({"type": "assistant", "message": {"model": model, "content": []}}) + "\n")
        with open(os.path.join(folder, "agent-%s.meta.json" % aid), "w", encoding="utf-8") as f:
            json.dump({"description": label, "model": model}, f)


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = save_run.main(argv)
    return code, out.getvalue()


def stem_for(result):
    import datetime
    return datetime.date.today().isoformat() + "-" + save_run.slugify(result["question"])


def main():
    tmp = tempfile.mkdtemp(prefix="dr-save-run-test-")
    try:
        tdir = os.path.join(tmp, "transcripts")
        make_transcripts(tdir)
        out_dir = os.path.join(tmp, "reports")
        res_path = os.path.join(tmp, "result.json")
        with open(res_path, "w", encoding="utf-8") as f:
            json.dump({"agentCount": 2, "totalTokens": 123456, "logs": [], "result": RESULT}, f)

        print("save_run.py: audit and draft report")
        code, out = run(["--transcript-dir", tdir, "--result-file", res_path, "--out-dir", out_dir])
        stem = stem_for(RESULT)
        md = os.path.join(out_dir, stem + ".md")
        check("exits 0", code == 0, out)
        check("audit is clean for agents on their role's model", "MODEL AUDIT: clean" in out, out)
        check("json saved", os.path.isfile(os.path.join(out_dir, stem + ".json")))
        check("draft .md written and announced", os.path.isfile(md) and "DRAFT  " + md in out, out)
        text = open(md, encoding="utf-8").read() if os.path.isfile(md) else ""
        check("draft carries the audit verdict and size", "**MODEL AUDIT: clean.** 2 agents, 123,456 tokens" in text)
        check("draft carries citation accuracy", "**Citation accuracy:** 64%" in text)
        check("accuracy under 70% is flagged provisional", "treat the whole report as provisional" in text)
        check("partials listed, pipes escaped", "A claim \\| with a pipe" in text)
        check("untraceable sentences listed verbatim", "An invented sentence." in text and "Another one." in text)
        check("unanswered and killed sub-questions named", "unanswered: 2. The register question" in text
              and "killed-in-verification: 3. A killed one" in text)
        check("rescue with nothing saved says so", "0 claims saved. Nothing saved" in text)
        check("hypotheses table present", "| 1 | H1 holds | surviving |" in text)
        check("two TODOs left for the session", text.count("TODO:") == 2, str(text.count("TODO:")))
        check("answerFirst quoted for the session", "> Yes, on this evidence." in text)

        print("an existing .md is never overwritten")
        os.remove(os.path.join(out_dir, stem + ".json"))
        with open(md, "w", encoding="utf-8") as f:
            f.write("hand-written summary")
        code, out = run(["--transcript-dir", tdir, "--result-file", res_path, "--out-dir", out_dir])
        check("exits 0", code == 0, out)
        check("hand-written .md kept", open(md, encoding="utf-8").read() == "hand-written summary")
        check("says no draft was written", "already exists; no draft written" in out and "WRITE THE SUMMARY TO" in out, out)

        print("a failed launch gets a failed-launch draft")
        bad = {"question": "A launch that failed at intake", "error": "MODEL CHECK FAILED: claude-x"}
        bad_path = os.path.join(tmp, "bad.json")
        with open(bad_path, "w", encoding="utf-8") as f:
            json.dump({"agentCount": 0, "logs": [], "result": bad}, f)
        code, out = run(["--transcript-dir", os.path.join(tmp, "missing"), "--result-file", bad_path, "--out-dir", out_dir])
        bad_md = os.path.join(out_dir, stem_for(bad) + ".md")
        bad_text = open(bad_md, encoding="utf-8").read() if os.path.isfile(bad_md) else ""
        check("exits 0", code == 0, out)
        check("draft says failed launch and quotes the error", "## Failed launch" in bad_text and "MODEL CHECK FAILED" in bad_text)
        check("no answer section for a failed launch", "## The answer" not in bad_text)

        print("a sparse result renders without crashing")
        sparse = {"question": "Sparse", "depth": "quick", "answerFirst": "Thin."}
        text = save_run.render_md({"question": "Sparse", "depth": "quick", "result": sparse}, "x.json")
        check("quick run: rescue marked not part of the depth", "not part of a `quick` run" in text)
        check("quick run: no citation audit stated", "not measured in this run" in text)
        check("missing steelman flagged", "NOT PRODUCED" in text)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("\n%d passed, %d failed" % (passed, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
