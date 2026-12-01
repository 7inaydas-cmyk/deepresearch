# deepresearch

A research engine that refutes its own findings before showing them. Its domain is not
"search" but the gap between what a model returns and what the code is entitled to believe.

## Language

### The model seam

**Model seam**:
The one place a model's output enters the engine. Everything the engine believes about a
response is decided here, not at the call sites that consume it.
_Avoid_: API layer, LLM wrapper, boundary

**Shaped response**:
A model response coerced to the schema that requested it: every declared array is a list,
every array item is a real object carrying its required keys, every enum value is in its
enum, the boolean is a boolean. The only form a caller ever sees.
_Avoid_: validated output, parsed result, clean response

**Shortfall**:
A required field that is absent, or an array shorter than the minimum its schema declares.
Never an answer; always a defect in the response.
_Avoid_: empty result, the model declined

**Sentinel**:
The literal `<UNKNOWN>` the structured-output path intermittently returns in place of a
value. Transient and retryable, never data.

**Silent discard**:
A model-supplied value dropped by the engine with no log line. The project's defining bug
class: nine of its recorded faults had silence as their only signature.
_Avoid_: filtered out, skipped

### Running

**Depth**:
How much of the pipeline a run buys: `quick`, `standard` or `exhaustive`. One named
budget covering perspectives, search waves, claims verified, critics, and whether the
citation audit and rescue pass run at all. A depth is contract data, never a literal in
either runtime — the two hand-maintained copies drifted, and a reader comparing runs at
the same named depth had no way to see it.
_Avoid_: mode, level, effort

**Orchestrator model**:
In the Claude Code build, the model that runs the judgment calls that frame, steer and
write a run: framing, search plan, gap analysis, synthesis, the steelman re-ask and the
critics. Default `claude-opus-5-5` at effort `xhigh`. See ADR-0007.
_Avoid_: main model, session model (the launching session's model plays no part in routing)

**Researcher model**:
In the Claude Code build, the model that runs every other call: search, extraction,
rescue, the verify panel and its re-runs, and the citation audit. Default
`claude-haiku-5-5` at effort `high`. A calibration measures the panel AS RUN on this
model; a κ from another model does not transfer.
_Avoid_: worker, subagent model

### Verification

**Claim**:
One falsifiable statement extracted from a source, with a verbatim quote.

**Lens**:
One of three distinct adversarial readings of a claim: quote-support, counter-evidence,
provenance. Three different lenses, never three identical skeptics.
_Avoid_: judge, verifier, critic (which is a different thing)

**Panel**:
The three lenses voting on one claim. Two refutations kill.

**Refute** / **Kill**:
A lens refutes a claim; the panel kills it when two lenses refute. A killed claim is
removed from the evidence, never from the record.
_Avoid_: reject, filter, fail

**Confirmed**:
A claim that survived the panel. Means "survived a filter of unknown accuracy", not "true".

**Citation audit**:
A blind re-fetch of a confirmed claim's source, judged by an agent that has not seen the
original quote. Can demote a claim the panel passed.
_Avoid_: fact check, link check

**Partial**:
A citation-audit verdict: the page points this way but the statement adds scope, certainty
or specificity the page does not carry. A partial on a panel survivor triggers
**restate-or-drop**; a partial is kept only when no re-audited restatement came back.

**Restate-or-drop**:
What the audit does with a partial survivor: rewrite the claim to what the auditor's located
quote supports, then re-audit the rewrite blind against the same page. Supported: the weaker
claim replaces the original, which travels in `restatedFrom`. Partial or unsupported again:
demoted, exactly like unsupported. Both builds share the rule through `demotion_set`.
_Avoid_: softening, rewording (the rewrite is re-audited; it is not an edit)

**Killed-in-verification**:
A coverage status set after the panel and the audit: the gap analyst saw the sub-question
answered, but every claim behind that answer died. The analyst's table is a pre-panel
snapshot; the report publishes the reconciled one.
_Avoid_: unanswered (nothing was missing - it was found and refuted)

**Critic**:
The agent that audits the finished summary for statements tracing to no confirmed claim.
_Avoid_: reviewer, lens

**Untraceable statement**:
A sentence in the summary that the critic could not trace to any confirmed claim. An
orchestrator hallucination.

### Sources

**Tier** (T1–T5):
A source's grade, decided by host rules in `contract/tiers.json`, never by a model's
opinion. T4 is discovery-only; T5 is excluded.
_Avoid_: quality score, reliability rating

**Resolver**:
A host such as `doi.org` that redirects to a publisher and is not itself a source. Graded
`T?` until resolved.

**Citable**:
A tier the engine may use as sole support for a claim.

### Framing

**Framing contract**:
What is written before any search: the decision at stake, the assumptions, and the
hypotheses with their kill criteria. Each field is either supplied or drafted.
_Avoid_: scope, plan (which comes after and is separate)

**Supplied field**:
A framing-contract field that arrived from outside the engine, ratified by a person. The
engine never re-derives a supplied field.
_Avoid_: user input, override, grilled field (grilling is one way a field gets supplied, not
the only way)

**Drafted field**:
A framing-contract field the model wrote because it was not supplied. A drafted field is a
premise to test; a supplied field is a decision to respect.
_Avoid_: generated, default, fallback

**Provenance**:
Which fields of a framing contract were supplied and which were drafted. Travels with the
report, because a drafted assumption and a supplied one look identical in the JSON and mean
opposite things.
_Avoid_: source, origin, author

**Kill criterion**:
The specific evidence that, if found, would eliminate a hypothesis. Written before
searching so the search exists to discriminate, not to confirm.

**Adjudicated**:
A hypothesis is adjudicated when the evidence has marked it killed, surviving, or untested,
with back-references to the claims that decided it. An unadjudicated hypothesis is
decorative.

### Measurement

**Calibration**:
Re-running the panel on the same claims and measuring whether its verdicts repeat.
Measures reliability, never validity.

**Gate**:
The pre-registered thresholds a calibration result is read against. Amended only by dated
change, and only ever made stricter.

**Dropped-claim sample**:
Claims the verification budget discarded, verified anyway to measure whether the ranking
selects for verifiability.

**Probe**:
A defect injected into a finished report on purpose, to measure whether a checker catches
it. The only ground truth this domain has.

**Instrument**:
One check the engine makes in code rather than by asking a model. Two kinds, and the
contract says which each one is: a **gate** accepts or rejects, so it can be wrong in two
directions; a **transform** maps input to output with no verdict. Note the collision and
keep them apart: the *calibration* **Gate** above is a set of pre-registered thresholds,
not an instrument.
_Avoid_: check, validator, guard

**Reference**:
An input an instrument must answer correctly, recorded in `contract/conformance.json`.
Every gate carries a **good** reference it must accept and a **bad** one it must catch,
and its bad references must produce an answer no good reference produces — a gate whose
bad cases answer like its good ones has never been observed to reject anything, and a
check that cannot fail is indistinguishable from no check. Proved at preflight, before
any API call. Distinct from a [Probe], which tests a checker against a finished report
rather than testing the checker's own code.

**Quote location**:
Where a [claim]'s verbatim quote actually sits in the page it was extracted from, decided
in code rather than asked of a model. Graded, never boolean: located / located-elided /
located-approx / partial / not-found / unverifiable. `unverifiable` means the page was
empty or the quote too short to judge, and is never evidence of fabrication.
_Avoid_: quote check, verbatim validation, hallucination detection

**Prose gate**:
The refusal to hand a model extracted text that is not readable prose. A PDF whose font
encoding defeats extraction yields control characters, and a model shown those returns
fluent invented quotes - so the text is refused as unreachable instead.
_Avoid_: sanity check, garbage filter

**Pre-registered hypothesis**:
A hypothesis with its kill criterion written into the framing contract BEFORE any search
ran. Every entry in `hypothesisVerdicts` is stamped `preRegistered`, because the synthesis
step can also invent a hypothesis after seeing the evidence and adjudicate that — which is
a summary of the evidence, never a test of anything.
_Avoid_: hypothesis (unqualified), verdict

**Wasted recovery**:
The seam rescuing a model-supplied payload and its consumer discarding it — recovered
`<item>`-wrapped strings meeting an array that requires objects. Worse than never
recovering, because the corrective retry re-asks the same question and gets the same shape,
so the whole retry budget burns on a payload already in hand.
_Avoid_: parse failure, dropped item

**Challenged backend**:
A search backend that reached the network and was refused — an anti-bot interstitial, a
403, a rate limit. Distinct from a dead parser and from a poisoned one: the three have
three different fixes, and `stats.searchHealth` names which.
_Avoid_: failed backend, search error

**Poisoned backend**:
An engine that answers successfully with results about something else. Counting results
is not the same as getting answers, and the pipeline's only symptom was the picker
choosing nothing.
_Avoid_: bad results, irrelevant hits

**Control arm**:
The same probe scored against output where nothing was planted. Whatever the scorer
credits there is the false-positive floor, and a detection rate that does not clear it is
not evidence of detection.
_Avoid_: baseline, clean run

**Read provenance**:
How the engine actually obtained the page behind a [claim] — the full page, an abstract
because the publisher blocked it, an archived copy, or nothing at all. Recorded at the
fetch seam and, from 2026-09-08, consulted by the judgements rather than only reported.
An unread page is an infrastructure limit, never a finding about the claim.
_Avoid_: fetch status, source quality, via

**Evidence base**:
How many citable sources a finished report actually rests on, carried as a number and a
`thin` flag. A label on the report, never a reason to withhold it: a thin run is evidence
about the retrieval path, and twice it has been the only signature of a real bug.
_Avoid_: source count, coverage, thin-run abort

**Silent accounting**:
A number the engine reports as complete while a contributing quantity goes uncounted. The
token totals were this for the tool's whole life: cache tokens were never added, and read
as zero either way, so the omission had no signature. Distinct from a [silent discard],
which loses data rather than mis-sums it.
