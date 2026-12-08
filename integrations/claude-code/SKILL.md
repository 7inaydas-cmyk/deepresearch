---
name: deepresearch
description: >
  Deep research that refutes its own findings before showing them. Kills weak claims with a
  3-lens adversarial panel, re-checks every citation blind against the live page, and audits
  its own summary for statements no source supports. Writes falsifiable kill criteria before
  it searches. Use when being WRONG is expensive: 'deep research on X', 'is it true that X',
  'settle this', 'due diligence', 'what does the evidence actually say'. Keyless search, no
  paid search API. Slower and far more rigorous than a quick web lookup — prefer it over
  /deep-research when correctness matters more than speed.
---

# deepresearch

A research harness that assumes its own output is wrong until proven otherwise.

## Why this exists

Measured reality for cited AI reports (all verified against primary sources):

- Citation **links** resolve over 94% of the time, but only **39-77% of citations actually
  support the claim** attached to them (arXiv:2605.06635, 14 models).
- **84.7% of final-report errors originate at the orchestrator**, not at retrieval
  (arXiv:2608.24306). The synthesis step invents things the sources never said.
- Critical hallucinations occur **in intermediate planning steps** and are **invisible to
  end-to-end checks** (DeepHalluBench, arXiv:2601.22984). No evaluated system reached
  robust reliability.

So checking that the links work is not fact-checking. This harness adds two passes the
built-in `/deep-research` does not have: a **blind citation-support audit** and a
**process critic**.

## What it fuses, and from where

| Component | Origin | What it buys |
|---|---|---|
| N-vote adversarial kill (2 of 3 refutes → claim dies) | Claude Code `/deep-research` | Kills plausible-but-wrong claims |
| **3 different lenses** instead of 3 identical skeptics | Stanford STORM personas | Redundancy catches one failure mode; diversity catches three |
| Sub-question checklist + recursive gap-deepening waves | GPT-Researcher (89.11 / 94.29 citation precision/recall, DeepResearchGym) | Makes "comprehensive" measurable instead of vibes |
| Free, keyless search only | ByteDance deer-flow default | zero search cost, no Tavily/Serper key |
| **Blind citation audit** over the full pool, with power to demote | DeepResearch Bench FACT harness | Catches the 20-60% of citations that don't support their claim |
| **Process critic** (audits the plan and traceability) | DeepHalluBench | Catches orchestrator-invented facts |
| **Rescue pass** for wiped-out sub-questions | found by this harness auditing itself | Stops an aggressive panel from silently deleting half the answer |
| **Framing contract** — decision at stake, assumptions, hypotheses + kill criteria | mega_research Phase 0 | Prevents a beautifully sourced answer to the wrong question |
| **Deterministic source tiering** (`tierOf`, T1–T5) | mega_research, hardened here | Source quality becomes a pure testable function, not model mood |
| **Answer-first synthesis** — hinge number, base rate, mandatory steelman | mega_research | Inference stops wearing the costume of fact |
| **Validation adapter at the model seam** | a live crash | A string where a list was expected is rejected, not iterated |
| URL dedup, prompt-injection hardening, host-spoof-safe labels | Claude Code built-in | Web content is treated as evidence, never as instructions |

## Models: Opus orchestrates, Haiku researches

Every model call is routed by role at one seam (`agentChecked` in `deepresearch.js`), with
pinned model IDs:

| Role | Model | Effort | Calls |
|---|---|---|---|
| orchestrator | `claude-opus-5-5` | `xhigh` | framing contract, search plan, gap analysis, synthesis, steelman re-ask, process critics: about 6-8 per standard run |
| researcher | `claude-haiku-5-5` | `high` | search, fetch + extract, rescue, the 3-lens verify panel with its calibration and dropped-claim re-runs, citation audit + restate: everything else, about 150 |

- This holds whatever model the launching session is on. Every call names its model, and
  that wins over `CLAUDE_CODE_SUBAGENT_MODEL`: measured 2026-12-01 with it set to `sonnet`,
  every agent ran on the model its call named. The post-run audit re-checks it every run.
- Before any research, one trivial call per distinct model and effort checks that it
  answers. A wrong or unavailable ID stops the run with `MODEL CHECK FAILED` naming it.
- Every report carries `stats.modelRouting`: the routing it used and calls per role.
- To override for ONE run, only when the user asks for it (say, a high-stakes question where
  they want the panel on Opus), pass `args.models`, e.g. `{ researcher: 'claude-opus-5-5' }`
  or `{ orchestrator: { effort: 'high' } }`. A malformed value is rejected before any model
  call.
- **The advisor.** Workflow subagents are given an `advisor` tool (an Opus 5.5 advisor)
  even with no advisor configured. Researcher prompts ask the model not to call it, so the
  verdicts stay the researcher model's own. That is an instruction, not a switch; the
  post-run audit below counts any advisor call that happened anyway. If one ever shows up,
  tell the user. The hard switch is `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`, which removes the
  advisor from every subagent and workflow, not just this one.

## How to run it

**Always invoke by `scriptPath`, not by `name`,** with the absolute path of this skill's
folder, which Claude Code prints as "Base directory for this skill" when the skill loads:

```
Workflow({
  scriptPath: '<Base directory for this skill>/deepresearch.js',
  args: { question: '<the fully-specified question>', depth: 'standard' }
})
```

> **Why not `~/.claude/skills/...`?** The Workflow tool does not expand `~`. Measured
> 2026-12-01 on Windows: `~/.claude/skills/deepresearch/deepresearch.js` failed with
> "Workflow script file not found", and the absolute path launched.

> **Why not `name: 'deepresearch'`?** Measured, not assumed: a run launched by name
> executed a stale 655-line snapshot of this script while the file on disk was 734 lines
> with five fixes applied. Name resolution serves a registry snapshot taken when the name
> was first registered in the session, so edits made mid-session are silently ignored.
> `scriptPath` always reads the current file. If you have just edited the script, `name`
> will run the old one and you will not be told.

`args` also accepts a plain string, optionally depth-prefixed: `'exhaustive: my question'`.

### Before invoking

**Sharpen the question first.** A vague question wastes the whole run — the scoper will
invent a checklist for a question the user did not ask. If the request is underspecified
("what car should I buy", "is X worth it"), ask 2-3 clarifying questions, then weave the
answers into the question you pass.

State any load-bearing premise explicitly. The scoper is instructed to turn asserted
premises into sub-questions to *test*, not to assume — but only if it can see them.

**Better: pass what you settled as a contract, not as prose.** `args.contract` takes an
object with any subset of the SIX framing fields: `decisionAtStake`, `keyQuestion`,
`assumptions`, `whatWouldChangeTheAnswer`, `hypotheses`, `needsGeneralWeb` (a boolean;
this build's search is the runtime's WebSearch, so it has no degraded mode to report, but
the field keeps contract files interchangeable with the Python CLI). Supplying the other
five still drafts `needsGeneralWeb` in a framing call. Supplied fields are never re-derived — the model
drafts only what is missing (typically the hypotheses and their kill criteria) — and the
report's `scopeContract.provenance` says, per field, which were yours and which were drafted.
Weaving answers into the question string throws that structure away one call later.

### Choosing depth

| depth | agents | use for |
|---|---|---|
| `quick` | ~35 | a factual lookup, a sanity check, a fast second opinion. No deepening, no citation audit, no rescue. |
| `standard` | ~165-225 | **the default.** 1 deepening round, up to 30 claims × 3 lenses, citation audit, rescue pass, 2 process critics. |
| `exhaustive` | ~290-300 | decisions with real consequences, contested topics, anything the user will act on. 2 deepening rounds, up to 50 claims, 3 critics. |

Minutes, tokens and price per depth, as measured, are in **Cost** at the end: read it and
tell the user the price before launching. Concurrency is capped at `min(16, CPUs - 2)` per
workflow, so agents queue.

## Measuring the tool rather than the topic

`args: {question, depth, calibrate: N}` re-runs the panel on N claims and reports Cohen's
kappa, Scott's pi, per-lens agreement and a pre-registered gate verdict. It roughly
doubles the verify cost for those N claims, so do not add it to an ordinary research
request. **The gate needs N ≥ 30** — below that it returns `underpowered` on purpose,
because one flipped claim moves kappa by about the width of the bands at that size.

`args: {question, depth, sampleDropped: N}` verifies N of the claims the verify cap
discarded and reports their survival rate beside the kept claims'. The cap drops most of
the evidence — typically around 80% — and nothing checked whether the ranking that chooses
what to drop predicts anything. Eleven samples now, the largest at n=30 under
importance-first ranking: **29 of 30 dropped claims survived (97%) against 87% of kept**
— the same direction as every earlier sample, and Fisher's exact test still cannot
separate it from chance (p = 0.35). Every archived sample predates the 1.18.3 uniform
draw, so treat the table in README #9 (6 of 10 samples in the no-consistent-signal
band) as the record and read `droppedSample.reading` before treating the cap as a
quality filter. It costs one panel pass over N claims.

Both instruments run before synthesis and are published even when synthesis fails — a
failed run is when you most want to know whether the panel was behaving.

Read `calibration.gateVerdict` with `calibration.perLens` beside it. A clean aggregate
with one lens below 0.4 is capped at `usable but noisy`, because a 2-of-3 vote can turn
unstable raters into a stable-looking verdict.

## Before you trust a thin result: check search coverage

**This build cannot measure its own search coverage, and you should know that before you
look for the number.** The searching is done by subagents through the runtime's own
WebSearch, so the orchestrator never sees per-backend attempts or results — `stats` here
carries no `searchHealth`, no `fetchVia`, no `pickStarvation`. Only the Python CLI
(`python3 -m deepresearch`) emits those. Audited 2026-09-15: this section previously told
you to read `stats.searchHealth`, a field this runtime has never produced, so the check
could never fire and the degradation it exists to catch stayed invisible.

What you CAN read here: `sources[]` and their tiers. If every source is a journal, a DOI
or an encyclopedia and nothing came from the general web, the run is scholarly-only —
say so, and treat coverage gaps as a search artefact rather than evidence of absence.

For the Python CLI, `stats.searchHealth` gives per-backend attempt and result counts.
DuckDuckGo and Mojeek answer a challenged IP with a page that parses to **zero results
while reporting `ok`**, so a run can quietly become scholarly-only and still read as
complete. When every general-web backend shows 0, say so, and treat coverage gaps as a search artefact rather
than evidence that nothing exists.

The fix is a local search index, verified working 2026-09-06 — on the same query it took
a degraded host from 6 scholarly URLs to 31 results including practitioner blogs:

```bash
cd contrib/searxng && docker compose up -d
export DR_SEARXNG_URL=http://127.0.0.1:8888
sh verify.sh
```

## After the run: audit the models, then save the report

Do this before presenting anything. You need two paths from the Workflow tool: the
**Transcript dir** printed when the run launched, and the **output-file** in its completion
notification.

```bash
python3 "<Base directory for this skill>/save_run.py" --transcript-dir "<Transcript dir>" --result-file "<output-file>"
```

On Windows use `python` for `python3`. The script reads every agent's transcript, checks
that each ran on its role's model and effort, counts advisor calls, writes
`<YYYY-MM-DD>-<slug>.json` (the full result, the audit and the run log) to
`$DEEPRESEARCH_REPORTS_DIR`, and writes a draft `<YYYY-MM-DD>-<slug>.md` beside it. The
draft carries every number this section and the next ask for, copied from the JSON: the
audit verdict, the five numbers, coverage, rescue, the hypotheses, the claim counts, and
the critics' untraceable statements listed verbatim. It leaves two `TODO`s for you: the
answer, and which untraceable statements you struck. It never overwrites an existing `.md`.

- **`MODEL AUDIT: clean`**: say so in one line when you present the report.
- **Anything else** (for example `MODEL MISMATCH`, `ADVISOR USED`, `UNVERIFIED AGENTS`,
  `TRANSCRIPTS MISSING`, `NO TRANSCRIPTS`, `NO ROUTING IN REPORT`): put it at the top of
  what you present, with the lines the script printed. Never describe the run as
  Haiku-researched and Opus-orchestrated when the audit says otherwise.
- **The result is an `error`** (`MODEL CHECK FAILED`, `contract rejected`,
  `models rejected`, `Search plan unusable`): the run stopped before it produced research.
  Report it as a failed launch, quoting the error, never as a finding. Still run the
  script so the attempt is recorded.
- **`ERROR: no reports folder`**: the run still happened. Present it, and tell the user it
  was not saved because `DEEPRESEARCH_REPORTS_DIR` is not set.
- **Retrying costs a full run.** `resumeFromRunId` reuses only the unchanged *prefix* of
  agent calls, and this script starts its calls in parallel, so their order differs from one
  launch to the next. Measured 2026-12-01: a resume after a failed synthesis reused 9 of 315
  saved results and re-ran everything else. Ask the user before retrying, and tell them it
  costs a full run. A resumed run writes into the same transcript folder; the script
  recognises that and prints a note instead of a flag.

Then fill the two `TODO`s in the draft `.md` the script printed, so the file holds what
you present.

## Reading the result

Report these five things. Do not bury them.

1. **`citationAudit.citationAccuracy`** — of every verified claim, the percentage whose
   cited page, re-fetched blind, actually supports it. **This is the single most important
   number in the output.** Under ~70% means treat the whole report as provisional and say
   so. Also report `demotedBySurvivingPanel`: claims the panel passed but whose sources
   turned out not to say what they were read as saying. Never present a report without
   these numbers when they exist.
2. **`citationPartials`** — claims the blind re-fetch rated `partial`: the page points this
   way, but the statement adds scope, certainty or specificity the page does not carry.
   A partial panel SURVIVOR is restated to what the page carries and re-audited
   (restate-or-drop): a supported restatement replaces it, with the original kept in
   `restatedFrom` in `citationDetail`, and one that still fails is demoted like
   `unsupported`. The partials left were kept because no re-audited restatement came back,
   so they are published with nothing but a note. Measured with injected defects: of five fabrications
   the auditor caught all five, but rated three of them `partial`, and those three were an
   inflated number, an invented attribution, and a claim widened to every adult on earth.
   Check this list before you quote a number or an attribution from the report.
3. **`processCritique.untraceableCount` and `untraceableStatements`** — assertions in the
   summary that trace to no verified claim. These are orchestrator hallucinations.
   `summaryAnnotated` is the original summary (before any strike) with each flagged sentence the critic quoted verbatim
   marked `[UNTRACEABLE: ...]` in place (`processCritique.markedInSummary` counts them);
   a flag the critic paraphrased cannot be marked, so read the list as well.
   **Strike them from what you tell the user**, and say you struck them. Read these, not
   `processCritique.verdict`: three fabricated sentences were appended to a real summary
   and the critic named all three while returning `material-gaps` on the clean and the
   degraded version alike. The verdict is a coarse tag, measured not to move. The list
   and the count are where the information is.
4. **`coverage`** — which sub-questions came back `unanswered`, and which read
   `killed-in-verification` (the gap analyst saw them answered, but every claim behind that
   answer died in the panel or the audit). Either is a hole in the answer, not a footnote.
5. **`rescue`** — present only when some sub-question lost every claim. `claimsSaved: 0`
   means the second attempt at primary sources also failed: that part of the question is
   genuinely unanswerable from what is on the web, and you must say so outright.

Also surface `refuted` (what got killed and by which lens — often more informative than
what survived), `contradictions` (never silently pick a side), and
`stats.claimsDroppedBeforeVerify` (claims that were never checked at all).

## Rules when presenting

- **Never upgrade the harness's confidence.** If a finding is `medium`, it stays medium.
- **A refuted claim stays refuted** even when it was the tidy answer the user wanted.
- If `confirmed` is 0 and `killed` is high, that is a real result: the sources were weak or
  the claims were overstated. Say that. Do not go find softer sources to fill the page.
- If the summary says `INFRASTRUCTURE FAILURE`, that is rate-limiting or API errors — not a
  research finding. Say so and offer to retry.
- Quote the numbers. "89.11% precision (DeepResearchGym, ICTIR 2026)" beats "very accurate".

## Reading the new fields

- **`answerFirst`** — the call, stated before any background. Lead with this.
- **`hingeNumber`** — the single number the conclusion rests on, and what happens if it is wrong by 2×. If the hinge is weak, the answer is weak, whatever the confidence labels say.
- **`baseRate`** — or an explicit statement that the evidence contains none. One case study is not a base rate.
- **`strongestArgumentAgainst`** — required, and checked in code rather than trusted: four of twenty recorded runs published a pointer at the field itself, with the argument nowhere else in the report. **`NOT PRODUCED`** means the re-ask failed too and the conclusion stands unopposed — supply the counter-case yourself, and expect `honestLimits.noSteelman` beside it. If it is merely thin, distrust the report.
- **`findings[].factOrInference`** — `fact` / `inference` / `assumption`. Never report an `inference` as though it were a `fact`.
- **`stats.sourceTiers`** — the tier census. **`T?` means a resolver** (doi.org): provenance unverified. An all-`T?` or all-`T3` run is weak evidence no matter how confident the prose sounds.

## DOI handling — why this matters

`doi.org` is a resolver, not a publisher, and it is **not fetchable**: it redirects to a
publisher that answers crawlers with a JS challenge (measured: ~212 bytes of "a required
part of this site couldn't load"). Both Crossref and OpenAlex return doi.org links, so a
scholarly run could fetch 16 sources and extract **zero** claims.

The extractor and the citation auditor are therefore instructed to fetch
`https://api.crossref.org/works/<DOI>` instead — keyless, and it returns title, journal,
year, authors and usually the full abstract. Measured effect on the same 16 sources:
**0 claims → 33 claims.**

## Known limits — state these, do not paper over them

- **Citation Accuracy is scored over the whole verification pool**, not over survivors.
  Auditing only survivors made it a rubber stamp — it returned 100% on three consecutive
  live runs because the weak claims were already dead. It is now an independent number and
  will vary. A claim can pass the adversarial panel and still be demoted by the audit: the
  panel judges whether the *argument* holds, the audit judges whether the cited *page*
  actually says it. Demoted claims appear in `refuted` marked `citation-audit`.
- **The panel is deliberately harsh.** The counter and provenance lenses default to refuting
  when uncertain. The support lens refutes only a material overreach it can name: a number,
  scope, cause, certainty or source the quote does not carry (ADR-0008). Measured on
  2026-12-02 with that lens and the extraction prompt of ADR-0009, standard runs killed 57%
  of claims on the minimum-wage question (κ 0.48, `usable but noisy`) and 30% on a
  remote-work question. Before those changes the minimum-wage runs killed 83-90%. The panel
  sometimes kills a true claim whose near-duplicate survives. Read `refuted` before
  concluding something is unsupported.
- **The scoper's checklist steers everything downstream.** If your question hands it a
  premise, it may verify that premise rather than test it. State premises as things to
  test, and read `processCritique.planFlaws` — that is where this shows up.
- **It cannot make sources exist.** On a topic with no primary sources, it correctly returns
  a mostly-empty report. That is the right answer, not a malfunction.
- **PubMed and PMC do not reach this build.** Measured 2026-12-01: `WebFetch` received a
  cookie wall from `pubmed.ncbi.nlm.nih.gov` ("Enable cookies ... and reload this page") and
  a reCAPTCHA page from `pmc.ncbi.nlm.nih.gov`, and PDFs arrive as raw binary. A quick run on
  a biomedical question read 1 of 10 sources. The extractors returned zero claims rather
  than inventing any, so the run says THIN instead of being wrong, but a biomedical answer
  from this build rests on whatever non-NCBI pages it could read. Say so when presenting one.
- **Trademark registers do not reach this build either.** Measured 2026-12-04 on two
  `exhaustive` brand-name clearance runs: all three sub-questions about the USPTO, EUIPO
  or WIPO registers came back `unanswered`, and where the rescue pass retried them it
  added 2 sources and saved 0 claims. The registers answer through a search form, and the
  researchers' `WebFetch` gets no records back from them. The run reports the gap instead
  of inventing records, but a question that hinges on a register gets no answer from it.
  Expect the same from other databases queried through a search form, such as company
  registers. Before launching, do the lookup another way (Justia's mirror of the USPTO
  register reads through a Firecrawl scrape; a domain's status comes from its registry's
  RDAP endpoint) and pass the result in `contract.assumptions`, or keep the register out
  of the question.
- **Research agents are told where files may go; nothing enforces it.** On 2026-12-01
  research agents left converted PDF text in the user's home folder. Every researcher
  prompt now says:
  - never write into the home or working folder;
  - read a PDF through a pipe;
  - if a file is unavoidable, put it in the system temp directory and delete it before
    finishing.

  That is an instruction, not a sandbox. If a run leaves a file in the home or working
  folder, say so when presenting the report.
- **Agents can read local notes.** Workflow agents receive Claude Code's memory index for the
  working folder, and nothing stops them from reading local files. In one run on 2026-12-02,
  a process critic read the project memory file and listed the reports folder, and quoted
  the memory in one caveat. No evidence-gathering agent did so in about 2,600 agents across
  five workflows. Do not keep conclusions about an open question in project memory or the
  working folder if a run on it must be independent.

## Cost

Search is free — the harness uses built-in `WebSearch` and `WebFetch` only, with no paid
retrieval key anywhere. The only cost is Claude tokens. Measured on this build, 2026-12-01
to 2026-12-04, every run's model audit clean:

| depth | agents | subagent tokens | minutes | price, about |
|---|---|---|---|---|
| `quick` | 35 | 1.8M | under 10 | $0.65 |
| `standard` | 165-224 | 8.6-11.8M | 20-25 | $3.10-4.35 |
| `standard` + `calibrate: 30` | 256 | 13.5M | 24 | $5 |
| `exhaustive` | 290-295 | 13.9-14.0M | 22-26 | $5.10 |

The price is scaled by tokens from one run whose per-model split was priced at December
2026 list prices: 11.8M tokens for $4.35, about $0.37 per million. That holds because
nearly all of it runs on the researcher model (Haiku 5.5, about 1/40th of Opus 5.5's
per-token price); the orchestrator model takes 6-8 calls a run, plus one model-check call
per distinct model and effort at the start. A run with `args.models` moving the researcher
to Opus costs many times more. Minutes were measured on one machine; they move with the
concurrency cap.
