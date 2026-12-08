---
status: accepted
date: 2026-12-02
---

# The support lens refutes only a material overreach it can name

The quote-support lens was told to "Be strict". The verdict rule shared by all three lenses
told it to "default to refuted=true when genuinely uncertain". On `claude-haiku-5-5`, the
researcher model since ADR-0007, that pair refuted 260 of 261 claims across run 2 and two
A/Bs. Near-verbatim claims were refuted too, on wording-level objections.

A kill needs two refutations. So the support lens had cast one before the counter and
provenance lenses voted, and either of those alone decided every claim. Neither model swap
fixed it. Moving the panel to Opus changed 7 of 42 verdicts. Moving extraction to Opus
changed none.

## Decision

The support lens now judges against a closed list of material overreach.

- **It passes** a claim that rewords, reorders, shortens or summarises its quote, spells
  out an abbreviation the quote or the research question makes plain, or attributes the
  quote to the cited source. A claim that says less than its quote also passes.
- **It refutes only** when the claim asserts something the quote does not carry and that
  changes what a reader would take as fact:
  - a number, date, unit or direction of effect;
  - a wider or different population, place, period or sample;
  - a cause where the quote gives only an association;
  - more certainty: a dropped hedge or condition, or a projection, estimate or self-report
    stated as fact;
  - a method, data source, named party or finding the quote does not mention.
- **It carries its own verdict rule** in place of the shared default. It sets
  `refuted=true` only if it can name the word, number or phrase that overreaches. Doubt
  about wording alone is not a reason to refute.

`VERIFY_PROMPT` uses a lens's own `verdict` when it has one. The counter and provenance
prompts are unchanged byte for byte, so they still default to refuting when uncertain.

## Evidence

A pre-registered test ran on 2026-12-02 (`wf_9e911135-5df`, 814 calls, model audit clean).
The pass marks and the decision rule were written before any judge call.

**The items.**
- **Planted items, labelled by construction.** 30 base quotes from the minimum-wage run's
  pages, each judged in three forms:
  - the quote itself as the claim (must pass);
  - a faithful paraphrase written by Opus (must pass);
  - one single-change overreach of an assigned type: number, scope, causation, certainty
    or attribution (must be refuted).
- **Real claims.** 169 of the 189 stored claims from run 2 and the extractor A/B. 20 were
  held out as the dev set for a pilot. The prompt did not change after the pilot.

Every prompt went verbatim, with the advisor note, at effort `high`:

| | Haiku, old prompt | **Haiku, new prompt** | Opus, old | Opus, new |
|---|---|---|---|---|
| Quote itself as the claim: passed | 12 of 30 | **30 of 30** | 30 of 30 | 30 of 30 |
| Faithful paraphrase: passed | 15 of 30 | **29 of 30** | 28 of 30 | 30 of 30 |
| Planted overreach: refuted | 59 of 59 | **55 of 59** | 56 of 59 | 57 of 59 |
| Real claims: refuted | 169 of 169\* | **147 of 169** | 144 of 169\* | 136 of 169 |

\* Stored verdicts from the earlier A/Bs.

**Agreement with Opus.** On the real claims, Haiku with the new prompt agreed with Opus with
the new prompt on 84% of claims: Cohen's κ 0.42, Gwet's AC1 0.78. Every pre-registered mark
held: specificity at least 90% and 80%, sensitivity at least 80%, κ at least 0.40, refute
rates within 15 points. The decision rule therefore kept the lens on Haiku.

## Consequences

- **A faithful claim now passes.** With the old prompt, Haiku refuted 18 of 30 claims that
  were their own quote, word for word. With the new prompt it passes 59 of 60 faithful
  controls and still refutes 93% of planted overreach.
- **The real claims still mostly overreach their quotes.** Under the new prompt, Opus
  refutes 80.5% of them and Haiku 87%. The reasons the lens names are now specific:
  - commentary written into the claim ("the quote fully supports this", "does not meet the
    H3 kill criterion");
  - numbers and details from elsewhere on the page;
  - several findings in one claim.

  That is an extraction problem, and the extraction prompt is the next change.
- **κ against Opus on real claims is 0.42**, just above the 0.40 floor. On the planted items
  it is 0.92. The lens repeats a stronger model's reading of real claims only moderately
  well. A run's `calibration.perLens.support` is where to watch it.
- **The Python twin's support lens is unchanged.** It was not measured on the CLI's models,
  so this change does not transfer there by assumption.
- **Data:** the pre-registration, the review log of the planted items, the scripts and the
  analysis are in `support-lens-v2` in the owner's reports folder.
