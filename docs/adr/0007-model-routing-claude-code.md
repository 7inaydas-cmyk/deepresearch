---
status: accepted
date: 2026-12-01
---

# Model routing in the Claude Code build: an orchestrator model and a researcher model

No call in `integrations/claude-code/deepresearch.js` named a model. Every agent
inherited whatever the launching session ran on, which on the owner's machine meant
Opus at `xhigh` for about 160 calls a standard run, and a global
`CLAUDE_CODE_SUBAGENT_MODEL` could move it again without anyone touching this repo. A
report could not say what produced it, and a calibration κ could not say which model's
panel it measured.

## Decision

`agentChecked()` is already the one seam every model call passes through. It now decides
each call's model and effort from the call's label, using two roles:

- **orchestrator** (`claude-opus-5-5` @ `xhigh`): `framing`, `plan`, `plan:retry`,
  `gap-analysis:*`, `synthesize`, `steelman-retry`, `critic:*`. These are the calls that
  frame, steer and write the run, about 6-8 a standard run. The repo's own SKILL.md cites
  the finding that most report errors start at this orchestration step rather than at
  retrieval, so this is where the strongest model is spent.
- **researcher** (`claude-haiku-5-5` @ `high`): everything else, meaning search,
  fetch + extract, rescue, the verify panel and its calibration and dropped-claim re-runs,
  and the citation audit with restate-or-drop. That is about 150 calls and most of the
  tokens, at about 1/40th of Opus's per-token price.

Model IDs are pinned, not aliases. A new release should not silently change which model
does the refuting.

- **Unrecognised labels.** A label the router has never seen runs on the researcher model
  and is logged once, so a new judgment step cannot hide there.
- **Overrides.** `args.models` overrides either role for one run. A malformed value is
  rejected before any model call, as a malformed contract is.
- **Model check.** Before any research, one trivial call per distinct model and effort
  checks that the model answers. Measured 2026-12-01: an unknown ID fails each call at
  once and returns null. Without the check, a typo ran about 150 failed agents and
  surfaced at the end as AGENT FAILURE.
- **Record.** `stats.modelRouting` records the routing on every exit that ran a model
  call, and the model-check failure carries it too. The two intake rejections run before
  any call and carry none.
- **Precedence.** An explicit per-call model wins over `CLAUDE_CODE_SUBAGENT_MODEL`.
  Measured 2026-12-01 with it set to `sonnet`: every probe agent ran on the model its call
  named. The post-run audit re-checks this every run.

## The advisor

Claude Code 2.1.333 gives workflow subagents an `advisor` tool with an Opus 5.5 advisor,
even though the documentation says the advisor is off until configured and none was
configured. A researcher that consulted it would put the orchestrator model's judgement
inside verdicts reported and calibrated as the researcher's own. There is no documented
per-agent switch, and the global one (`CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`) removes the
advisor from all of a user's other work. So researcher prompts carry one line asking the
model not to call it.

That line is an instruction, not a guarantee. `save_run.py` reads every agent's
transcript after the run and reports, per agent, the model and effort its API requests
carried and any advisor call. It reads the orchestrator rule straight from
`deepresearch.js` so the two cannot drift apart.

## Consequences

- The panel's published reliability (κ 0.53-0.86 across topics, from runs on other
  models) does not carry over to Haiku. Measured 2026-12-01 on the minimum-wage question,
  with its saved framing contract, in two independent standard runs at `calibrate: 30`:
  - **Reliability.** κ was **0.59** (usable but noisy) in one run and **0.26** (noise) in
    the other.
  - **Support lens.** In both runs it refuted 93-100% of claims (its κ cannot be
    measured), so every claim started one refutation down.
  - **Kill rate against the audit.** The panel killed 83% and 90% of the pool. The blind
    citation audit, also on Haiku, had rated 23 and 20 of the killed claims *supported* and
    none *unsupported*.

  **The support-lens A/B.** Run 2's 42 support-lens prompts were sent verbatim to both
  models at effort `high`:
  - Haiku refuted 42 of 42, the same as in run 2.
  - Opus refuted 35 of 42, including 20 of the 23 claims the audit rated supported.
  - The lens fetches nothing; it judges a claim against its attached quote. So the
    excerpts `WebFetch` returns play no part in it, and the panel's model changes only 7
    of 42 verdicts.

  **The extractor A/B** (run `wf_03f7d95d-f77`, pre-registered). The 16 run-2 pages that
  yielded claims were re-extracted from their run-2 prompts, verbatim, on both models at
  `high`. Every claim was then judged with the production support-lens prompt on both
  models:
  - **The extractor's model is not the cause.** The production lens (Haiku) refuted 67 of
    67 Haiku-extracted claims and 80 of 80 Opus-extracted ones. The Opus lens refuted 82%
    and 90%.
  - **`WebFetch`'s page summary is not the mechanism.** The extractors read 13-14 of the
    16 pages as raw PDF text through `pdftotext`.
  - **Claim length is not what the production lens responds to.** Opus brought claims
    down to 1.42× their quote, near the Python build's 1.30, and the Haiku lens still
    refuted every one.

  **What the two A/Bs show** (exploratory). There are two problems.
  - **The Haiku support lens does not discriminate.** It refuted 260 of 261 judgments
    across run 2 and both A/Bs, including near-verbatim claims shorter than their quotes,
    on wording-level objections. A lens that refutes everything casts one of the two
    refutations a kill needs before the other lenses vote.
  - **Claims carry more than their quote, from both extractors:** method labels,
    populations, dropped hedges. The Opus lens refutes 86% of them. The archived
    September runs on this question had the support lens at 47-53%.

  Neither model swap fixes this. Moving the panel changes 7 of 42 verdicts, and moving
  extraction changes none. Until the Haiku lens can pass a faithful claim, no change at
  extraction can move the production kill rate. Data: `support-lens-ab` and
  `extractor-ab` in the owner's reports folder.

  **Resolved by prompt changes, with the models unchanged** (2026-12-02):
  - **ADR-0008** rewrote the support lens to refute only a material overreach it can name.
  - **ADR-0009** made each claim say no more than its quote.

  A standard run on the same question and contract, with `calibrate: 30`
  (`wf_7e32ee1f-cd5`), then gave:
  - **Kills:** 57% of claims, against 83-90% before.
  - **Calibration:** κ 0.48 (`usable but noisy`).
  - **Support lens:** refuted 20-30% of claims in the calibration passes, with κ 0.74. It
    had been unmeasurable.
  - **Citation accuracy:** 96.7%, against 58.5-73.2% before.

  The weakest lenses are now counter and provenance, at κ 0.41 and 0.40.
- The Python CLI is unchanged. Its `claude -p` harness has no `modelFlag`, so a CLI run
  still uses the machine's default model for every call. Porting the split there is a
  separate change in `engine.py` and `contract/providers.json`.
- The JS suite now asserts the model and effort each call hands the runtime, not just the
  routing table. A call site that bypassed the seam would fail it.
