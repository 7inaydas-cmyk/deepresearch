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

  An earlier-model run of this build (standing desks) already showed the same pattern at a
  lower rate: the support lens was in at least 57% of verdicts as a refutation, and 25 of
  30 kills were audit-supported. So `WebFetch`'s excerpts probably contribute, and Haiku
  pushes the support lens to near-constant refutation. Whether the panel should run on
  another model is an open decision.
- The Python CLI is unchanged. Its `claude -p` harness has no `modelFlag`, so a CLI run
  still uses the machine's default model for every call. Porting the split there is a
  separate change in `engine.py` and `contract/providers.json`.
- The JS suite now asserts the model and effort each call hands the runtime, not just the
  routing table. A call site that bypassed the seam would fail it.
