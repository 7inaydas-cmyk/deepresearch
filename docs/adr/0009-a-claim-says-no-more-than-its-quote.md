---
status: accepted
date: 2026-12-02
---

# A claim says no more than its quote

The extraction prompt asked each claim to "state whether the quote FULLY supports the claim;
if you must stretch, weaken the claim until it fits the quote". `EXTRACT_SCHEMA` has no
field for that statement, so the extractor wrote it into the claim. Claims arrived carrying
three kinds of extra material:

- **commentary:** "The quote fully supports this as stated in the abstract", "This is a
  secondhand description", "does not meet the H3 kill criterion";
- **details from elsewhere on the page:** numbers, dates, method names and populations;
- **several findings at once.**

The support lens judges a claim against its quote alone, so once it stopped refuting
faithful claims (ADR-0008) it still refuted most real ones, for carrying what their quotes
did not. Under the new support-lens prompt, Opus refuted 80.5% of 169 stored claims and
Haiku 87%. The blind citation audit had rated many of the same claims supported: the page
carried the extra detail, but the quote did not.

## Decision

Each claim now:

- **says no more than its quote.** The prompt names what a verifier will refute: any number,
  date, name, method, data source, population, place or period not in the quote; a cause
  for an association; a dropped hedge or condition.
- **moves context into the quote, not the claim.** Context from elsewhere on the page goes
  into the quote, which may join short verbatim passages with " ... ". A detail the quote
  cannot carry is left out. Naming the page's own authors or publisher is allowed.
- **states one finding and nothing else.** It carries no comment on how well the quote
  supports it, on what it does not show, or on the hypotheses and kill criteria. Weighing
  evidence is the synthesis step's job.

Every researcher prompt also ends with a no-files note: research agents had left converted
PDF text in the user's home folder. That part is not measured here (see Consequences).

## Evidence

A pre-registered test ran on 2026-12-02 (`wf_0a85f867-390`, 767 calls, model audit clean).

- **Pages and runs.** The 16 pages that yielded claims in the minimum-wage run 2, extracted
  on `claude-haiku-5-5` at `high`, 2 runs per prompt per page, in ABBA or BAAB order.
- **Old prompt.** Run 2's prompts, verbatim; the production code rebuilds all 16 byte for
  byte.
- **New prompt.** The new prompt on the same inputs.
- **Judging.** Every claim was judged by the support lens of ADR-0008 on Haiku (shipping)
  and on Opus (reference).

| | Old prompt | **New prompt** |
|---|---|---|
| Runs that yielded claims | 30 of 32 | 30 of 32 |
| Claims | 144 | 148 |
| Claims containing a number | 74% | 68% |
| Median claim length ÷ quote length | 2.03 | 0.90 |
| Median quote length (characters) | 132 | 206 |
| Quotes that join passages with " ... " | 1 | 39 |
| **Refuted by the support lens on Haiku** | 84% | **40%** |
| Refuted by the same lens on Opus | 70% | 17% |

Every pre-registered mark held:
- both refute rates fell by at least 20 points (by 44 and 53);
- yield held;
- the share of claims with a number fell 6 points, against a limit of 15.

**Haiku is stricter than Opus on the new claims** (40% against 17%). It refutes things a
quote does not carry that Opus reads charitably:
- a method label;
- a dropped "some" or "seems";
- "preferred" where the quote does not say so;
- an attribution the quote does not make.

These are small, literal overreaches the closed list names, not wording objections.

**The no-files note.** Runs that wrote a file:

| Note | Runs that wrote a file |
|---|---|
| none (old prompt) | 19 of 32 |
| a bare "write no files" | 4 of 32 |

One of those four put a flattened copy in `$HOME` to grep it. So the shipped note names the
system temp directory as the only place a file may go, and asks for it to be deleted before
the agent finishes. With the note appended, the 119 planted support-lens items kept their
verdicts: 118 of 119 with the first wording and 117 of 119 with the final one. The marks of
ADR-0008 still hold.

## Consequences

- **Claims are closer to their quotes and longer quotes carry the context.** The support
  lens's refute rate on real claims falls from 84% to about 40%. That moves the panel's
  kills onto the counter and provenance lenses, as the 2-of-3 design intended.
- **Some claims are faithful but thin.** One read "the page gives a range of 60% to
  two-thirds of median hourly earnings" without saying of what. The synthesis step sees the
  quote and the source, but a thin claim carries less on its own.
- **The final wording of the no-files note is untested in an extraction A/B.** A full run's
  before-and-after snapshot of the home and working folders is the check.
- **Data:** the pre-registration, the scripts and the analysis are in
  `extraction-prompt-test` in the owner's reports folder.
