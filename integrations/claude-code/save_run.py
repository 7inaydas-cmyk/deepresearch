#!/usr/bin/env python3
"""Audit a finished /deepresearch workflow run and save its report.

The workflow cannot write files, and it cannot see which model each of its agents
actually ran on - it only asks. This script runs after the workflow, in the session
that launched it, and does both:

  1. AUDIT - reads the run's agent transcripts and records, for every agent, the model
     and effort its API requests carried and whether it called the `advisor` tool.
     Each agent is checked against the routing the report says it used
     (stats.modelRouting): orchestrator labels on the orchestrator model, everything
     else on the researcher model. The label rule is read from deepresearch.js beside
     this file, so the audit and the router cannot drift apart.
  2. SAVE - writes <reports>/<YYYY-MM-DD>-<slug>.json holding the full workflow result,
     its log lines and the audit, then prints the matching .md path for the session to
     write its human-readable summary to.

    python3 save_run.py --transcript-dir <Transcript dir> --result-file <output file>

<Transcript dir> is printed when the Workflow tool launches the run; <output file> is
the `output-file` of its completion notification (a JSON object whose `result` is the
workflow's return value). The reports folder comes from --out-dir or the
DEEPRESEARCH_REPORTS_DIR environment variable; with neither, nothing is written.

The transcript format is Claude Code's internal one, not a public contract. Where an
agent's transcript carries no API request this script can read, the agent is listed as
UNVERIFIED rather than assumed fine.

Standard library only, Python 3.9+, like the rest of this repo.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# Fallback copy, used only if deepresearch.js cannot be read. The source of truth is the
# ORCHESTRATOR_LABEL literal in deepresearch.js.
FALLBACK_ORCHESTRATOR_LABEL = r"^(?:framing|plan|plan:retry|synthesize|steelman-retry)$|^(?:gap-analysis|critic):"
CHECK_PREFIX = "model-check:"


def orchestrator_rule():
    """The router's own label rule, read from deepresearch.js. (pattern, where-from)."""
    src = os.path.join(HERE, "deepresearch.js")
    try:
        with open(src, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"\s*const ORCHESTRATOR_LABEL = /(.+)/\s*$", line)
                if m:
                    return re.compile(m.group(1)), "deepresearch.js"
    except OSError:
        pass
    return re.compile(FALLBACK_ORCHESTRATOR_LABEL), "built-in fallback (deepresearch.js unreadable)"


def read_jsonl(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except ValueError:
                continue


def audit_agent(jsonl_path):
    """What one agent's transcript says it ran on."""
    meta_path = jsonl_path[:-len(".jsonl")] + ".meta.json"
    meta = {}
    try:
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, ValueError):
        pass
    models, efforts, msg_models = set(), set(), set()
    advisor_calls = advisor_results = 0
    for o in read_jsonl(jsonl_path):
        t = o.get("type")
        if t == "api-request":
            p = o.get("params") or {}
            if p.get("model"):
                models.add(p["model"])
            e = (p.get("output_config") or {}).get("effort")
            if e:
                efforts.add(e)
        elif t == "assistant":
            msg = o.get("message") or {}
            if msg.get("model") and msg["model"] != "<synthetic>":
                msg_models.add(msg["model"])
            for b in msg.get("content") or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "server_tool_use" and b.get("name") == "advisor":
                    advisor_calls += 1
                elif b.get("type") == "advisor_tool_result":
                    advisor_results += 1
    return {
        "agentId": os.path.basename(jsonl_path)[len("agent-"):-len(".jsonl")],
        "label": meta.get("description") or "",
        "requestedModel": meta.get("model"),
        "apiModels": sorted(models),
        "apiEfforts": sorted(efforts),
        "responseModels": sorted(msg_models),
        "advisorCalls": max(advisor_calls, advisor_results),
    }


def journal_started(transcript_dir):
    """agentIds the run's own journal recorded as started (empty set if unreadable)."""
    out = set()
    path = os.path.join(transcript_dir, "journal.jsonl")
    if os.path.isfile(path):
        for o in read_jsonl(path):
            if o.get("type") == "started" and o.get("agentId"):
                out.add(o["agentId"])
    return out


def audit(transcript_dir, routing, agent_count=None):
    rule, rule_from = orchestrator_rule()
    expected = None
    if isinstance(routing, dict) and isinstance(routing.get("orchestrator"), dict) and isinstance(routing.get("researcher"), dict):
        expected = {r: {"model": routing[r].get("model"), "effort": routing[r].get("effort")} for r in ("orchestrator", "researcher")}
    by_role, mismatches, unverified, advisor = {}, [], [], {}
    paths = sorted(glob.glob(os.path.join(transcript_dir, "agent-*.jsonl")))
    for path in paths:
        a = audit_agent(path)
        label = a["label"]
        role = "model-check" if label.startswith(CHECK_PREFIX) else ("orchestrator" if rule.search(label) else "researcher")
        bucket = by_role.setdefault(role, {"agents": 0, "models": {}, "efforts": {}})
        bucket["agents"] += 1
        for m in a["apiModels"] or ["(none recorded)"]:
            bucket["models"][m] = bucket["models"].get(m, 0) + 1
        for e in a["apiEfforts"] or ["(none recorded)"]:
            bucket["efforts"][e] = bucket["efforts"].get(e, 0) + 1
        if a["advisorCalls"]:
            advisor[label or a["agentId"]] = advisor.get(label or a["agentId"], 0) + a["advisorCalls"]
        if not a["apiModels"]:
            # A model check that failed never reached the API; anything else with no
            # request on record cannot be verified, and is never assumed fine.
            unverified.append({"label": label, "agentId": a["agentId"], "requestedModel": a["requestedModel"]})
            continue
        # A model check is audited against the role it checked (model-check:<role>).
        audit_role = label[len(CHECK_PREFIX):] if role == "model-check" else role
        if expected and audit_role in expected:
            want = expected[audit_role]
            # The response model is checked too: a request can name one model and the
            # reply come back from another (a fallback), and the reply is what ran.
            ran = set(a["apiModels"]) | set(a["responseModels"])
            if ran != {want["model"]} or (want.get("effort") and set(a["apiEfforts"]) != {want["effort"]}):
                mismatches.append({"label": label, "role": audit_role, "expected": want,
                                   "ran": sorted(ran), "apiModels": a["apiModels"],
                                   "responseModels": a["responseModels"], "apiEfforts": a["apiEfforts"]})
    flags = []
    if not paths:
        flags.append("NO TRANSCRIPTS")
    # Every agent writes one transcript, so a count that differs from the run's own agent
    # count means the audit is looking at the wrong or a partly cleaned folder - and
    # "clean" over the agents it can see would be a claim about agents it cannot.
    # One benign exception: a resumed run writes into the same folder, so it holds every
    # launch's agents (measured 2026-12-01: 623 transcripts for agentCount 316). When the
    # run's own journal started every one of them, they are this run's and all audited.
    resumed_note = None
    if isinstance(agent_count, int) and paths and len(paths) != agent_count:
        started = journal_started(transcript_dir)
        ids = {os.path.basename(p)[len("agent-"):-len(".jsonl")] for p in paths}
        if len(paths) > agent_count and started and ids <= started:
            resumed_note = ("resumed run: %d transcripts for agentCount %d, every one started by this run's "
                            "journal; all were audited" % (len(paths), agent_count))
        else:
            flags.append("TRANSCRIPTS MISSING" if len(paths) < agent_count else "EXTRA TRANSCRIPTS")
    if expected is None and paths:
        flags.append("NO ROUTING IN REPORT")
    if mismatches:
        flags.append("MODEL MISMATCH")
    if advisor:
        flags.append("ADVISOR USED")
    if [u for u in unverified if not u["label"].startswith(CHECK_PREFIX)]:
        flags.append("UNVERIFIED AGENTS")
    return {
        "agentsAudited": len(paths),
        "agentCountReported": agent_count,
        "resumedNote": resumed_note,
        "verdict": "clean" if not flags else " + ".join(flags),
        "expected": expected,
        "byRole": by_role,
        "mismatches": mismatches,
        "unverified": unverified,
        "advisorCalls": sum(advisor.values()),
        "advisorCallsByLabel": advisor,
        "labelRuleFrom": rule_from,
        "readMe": "byRole counts AGENTS by the model and effort their API requests carried. "
                  "A retried call is one more agent. 'clean' means every orchestrator agent ran on the "
                  "orchestrator model, every other agent on the researcher model, each at its effort, "
                  "and no agent called the advisor.",
    }


def slugify(text, words=8, cap=60):
    toks = re.findall(r"[a-z0-9]+", (text or "").lower())
    return ("-".join(toks[:words])[:cap].strip("-")) or "untitled"


def unique_path(folder, stem, ext):
    path = os.path.join(folder, stem + ext)
    n = 2
    while os.path.exists(path):
        path = os.path.join(folder, "%s-%d%s" % (stem, n, ext))
        n += 1
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit a finished /deepresearch run and save its report.")
    ap.add_argument("--transcript-dir", required=True, help="the run's Transcript dir, printed at launch")
    ap.add_argument("--result-file", required=True, help="the completion notification's output-file")
    ap.add_argument("--out-dir", default=os.environ.get("DEEPRESEARCH_REPORTS_DIR", ""),
                    help="reports folder (default: $DEEPRESEARCH_REPORTS_DIR)")
    ap.add_argument("--question", default="", help="override the question used for the file name")
    ap.add_argument("--audit-only", action="store_true", help="print the audit; write nothing")
    a = ap.parse_args(argv)
    # Labels are built from model output and page hosts; a Windows console or pipe in a
    # legacy code page would crash on the first non-Latin one, after the JSON is written
    # but before its path is printed (review 2026-12-01).
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

    try:
        with open(a.result_file, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as e:
        print("ERROR: cannot read the workflow result from %s: %s" % (a.result_file, e))
        return 3
    # The Workflow tool's output file wraps the return value; a bare result is accepted too.
    wrapped = isinstance(doc, dict) and "result" in doc and ("agentCount" in doc or "logs" in doc)
    result = doc["result"] if wrapped else doc
    if not isinstance(result, dict):
        print("ERROR: the workflow result is not an object (got %s)" % type(result).__name__)
        return 3
    # A run rejected at intake (contract/models) stops before any agent exists, so its
    # transcript folder may never be created; that is recorded, not an error. Any other
    # missing folder is a wrong path.
    if not os.path.isdir(a.transcript_dir) and not result.get("error"):
        print("ERROR: transcript dir not found: " + a.transcript_dir)
        return 2
    routing = (result.get("stats") or {}).get("modelRouting") or result.get("modelRouting")
    agent_count = doc.get("agentCount") if wrapped else None
    report_audit = audit(a.transcript_dir, routing, agent_count if isinstance(agent_count, int) else None)

    lines = ["MODEL AUDIT: " + report_audit["verdict"] + " (" + str(report_audit["agentsAudited"]) + " agents)"]
    if report_audit.get("resumedNote"):
        lines.append("  note: " + report_audit["resumedNote"])
    for role in ("orchestrator", "researcher", "model-check"):
        b = report_audit["byRole"].get(role)
        if b:
            lines.append("  %-12s %3d agents  models %s  efforts %s" % (role, b["agents"], json.dumps(b["models"]), json.dumps(b["efforts"])))
    if report_audit["advisorCalls"]:
        lines.append("  advisor calls: %d  %s" % (report_audit["advisorCalls"], json.dumps(report_audit["advisorCallsByLabel"])[:300]))
    for m in report_audit["mismatches"][:5]:
        lines.append("  MISMATCH %s: expected %s @%s, ran %s @%s" % (m["label"][:60], m["expected"]["model"], m["expected"].get("effort"),
                                                                  ", ".join(m["ran"]), ", ".join(m["apiEfforts"]) or "?"))
    for u in [u for u in report_audit["unverified"] if not u["label"].startswith(CHECK_PREFIX)][:5]:
        lines.append("  UNVERIFIED %s (no API request in its transcript)" % u["label"][:60])

    if a.audit_only:
        print("\n".join(lines))
        return 0
    if not a.out_dir:
        print("\n".join(lines))
        print("ERROR: no reports folder. Set DEEPRESEARCH_REPORTS_DIR or pass --out-dir; nothing was written.")
        return 2
    os.makedirs(a.out_dir, exist_ok=True)
    question = a.question or result.get("question") or ""
    stem = datetime.date.today().isoformat() + "-" + slugify(question)
    json_path = unique_path(a.out_dir, stem, ".json")
    md_path = json_path[:-len(".json")] + ".md"
    saved = {
        "savedAt": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "question": question,
        "depth": result.get("depth"),
        "transcriptDir": os.path.abspath(a.transcript_dir),
        "modelAudit": report_audit,
        "workflow": {k: doc.get(k) for k in ("agentCount", "totalTokens", "totalToolCalls")} if wrapped else None,
        "result": result,
        "logs": doc.get("logs") if wrapped else None,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(saved, f, ensure_ascii=False, indent=1)
    print("\n".join(lines))
    print("SAVED  " + json_path)
    print("WRITE THE SUMMARY TO  " + md_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
