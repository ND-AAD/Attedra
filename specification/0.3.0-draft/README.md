# Attedra specification 0.3.0 · Review draft

**14 December 2026** · [Published 0.2.0](../../Attedra_Specification.md) · [§13 Design options](../../Design_Options.md) · [§14 Chained assertions](Chained_Assertions.md) · [Comparison with reference 0.3.3](Comparison.md)

A drawing lists a door type. A detail describes that type. A specification sets a requirement for doors serving a particular room. A reader should be able to find the disagreement at the door and show which documents and links produced it. The reader must still be able to say that **no source stated the disputed value directly on that door**.

This edition is a proposed amendment to the published rules. Read §§1–12 and §13 of 0.2.0 with the six changes below, then apply [§14](Chained_Assertions.md). These texts together define the draft. At a conflict, the amendments below take precedence, then §14 within its subject, then §13 and the common rules. All other provisions and existing rule identifiers continue. In §11.1 the proposed edition is 0.3.0. The public contract remains 0.2.0 during review.

The words MUST, MUST NOT, SHOULD and MAY retain their normative meanings. Examples illustrate the numbered rules. Reference implementation versions, storage layouts, test IDs and agent interfaces have no normative effect.

## 1. Support follows the required properties

**Amends §§6.3.1, 13.3 and 13.11.** Replace the comparison of quads after dropping property selectors in §13.11 with the following rule.

For a directive, resolve each `@targets` member and each `@requires[].expectation` at admission. Compare their sets of **covered units**. A unit is a base expectation quad and a property, or the indivisible whole-Item removal at that quad. A whole reference to a populated row expands to every property on that row. A property reference expands to exactly that property. A null property value still names one property. A whole-Item removal permits only the whole reference. Required acts contribute no expectation units.

The two sets MUST be equal. Reject an unknown property, duplicate coverage, a mixture of whole and selected targets on one row, or an uncovered requirement. A new expectation MUST be covered in full. A directive reusing only part of an existing row MUST list each reused property. Every reused unit must independently meet the continuous outstanding support and compatibility tests of §13.3. A directive covering all properties can use the whole reference or a complete list of distinct property selectors. A directive with no expectation units has an empty target list.

Record support, release, capture and remaining work for each unit. Retracting the first support cannot expand a second support to other properties. For an earlier accepted receipt preserve the original spelling and admitted coverage. Recover that coverage from the verified requirements. If the receipt cannot establish it, return `admission_unverified` on import.

## 2. A writer opts into the executable vocabulary

**Amends §§10.4, 13.1 and 13.11.** Extend immutable `origin_format` metadata to `0.1.0`, `0.2.0` and `0.3.0`. A legacy triple uses the legacy adapter. An unversioned submission to the existing native quad interface uses 0.2.0. To submit a 0.3.0 Assertion, the writer MUST select a 0.3.0 entry point or explicitly bind that format to the record in the exchange envelope. An envelope for a fresh write has this shape.

```json
{
  "origin_format": "0.3.0",
  "record": {
    "item": "rule-detail", "context": "notes-issue-1", "source": "A-001", "option": null,
    "values": {
      "carry": {"@carry": {
        "scope": {"@ref": "item", "id": "P"},
        "along": "detail", "toward": "referrer",
        "pairs": [["acoustic_seal", "acoustic_seal", "equal"]]
      }}
    }
  }
}
```

The format is outside the quad and its domain values. Reject conflicting declarations and cross-format retries at an occupied quad with `format_mismatch`. Same-format retry, normalized equality and the explicit null coordinate continue to follow §13.1. Bind the origin format to its record in the receipt, integrity manifest, archive and restoration. A transport may batch records if each format remains unambiguous.

Only correctly placed 0.3.0 fields acquire §14 meaning. An older extension named `@carry`, `@chain` or `@follows` stays inert. Earlier ordinary typed links and values remain eligible under their own rules. Test each contributing origin independently, including coequal proposals, corrections and projections. A later directive cannot turn a quoted extension into an executable rule. Issue a new, attributable rule at a fresh quad to make it effective. Expose unsupported content under §10.4. Return `legacy_unrepresentable` with affected identities when an older response cannot preserve the proof.

The format of a reference implementation receipt is separate from this choice. A development archive that assigned `0.3.0` by inspecting values requires its original reader and evidence of the writer's intent. A matching string alone cannot establish native admission. Keep the original intact and reject unverified conversion. A new issuance may supply the missing attribution.

## 3. Two grounds can have one source

**Amends §§7.1.1, 7.2.2, 9.4.2 and 13.4.** Direct submitted comparisons still require distinct sources. When at least one side is carried under §14, compare distinct grounds. A ground is the triple of source, original Item and original property within a feasible frame. This triple describes a position. Each supporting Assertion still has its full quad and selector.

If one communication gives its type and instance incompatible values at the same meeting place, report an internal inconsistency. Keep the ordinary comparison outcome, the two grounds and their proofs. Use one family per work address, meeting Item, property and unordered source pair **with multiplicity**. The pair can be `[S, S]`. Never count two routes, two roles or two coequal carriers of the same ground as independent grounds.

Apply §14 clauses 8.1–8.7 to the family. Keep every finding and preserve the original review basis. Losing one route can change the explanation without changing what was reviewed. A material endpoint change after review needs a related unreviewed story. An intermediate link author is evidence for the route and acquires no attribution for the endpoint value.

## 4. A connection requirement asks for a pair state

**Amends §§13.3 and 13.5.** Apply the at-or-after issuance condition to values, whole removals and withdrawals. For `connect` and `disconnect`, the first qualifying **state** must occur at or after the directive's effective instant. The base act proving that state may be earlier. Either document can supply the act. Record its actual issuer, exact selector and effective time separately from the directive and capture time.

Where backfill proves the required pair state already held at adoption, capture at adoption. Keep the original requirement and expose drift. No positive-length outstanding period is created. A disconnection requires affirmative evidence of an inactive pair. Missing records, an absent pair or an unavailable perspective cannot prove it. Test each feasible history. If the outcomes or witnesses vary, retain the candidates under §§7.6.6 and 9.6.1. Do not infer a new act or require an artificial reversal.

Continue to test completeness against the original admission account. A first submission made with the earlier base act already known must omit a change that is already satisfied. A later lapse follows the existing terminal capture rules.

## 5. Hand over matching work before closing an option

**Amends §§13.5 and 13.6.** If a directive taking the last element of a source option resolves that option, test for hand-over against the last effective local comparison immediately before resolution and the resulting lower frame. Apply the same test to direct and carried work. Match the family, interpretation, actual endpoint carriers and compared positions, allowing the exact directive equivalence in §13.6. Resolve any tie under the applicable ordering rules.

For a proven match the option standing is `resolved`. Its matching story ends with `handed_over` and cites the directive. The lower work cites its predecessor and keeps a single owner. Retain other valid predecessor links. The old review stays with the old story. If a changed carrier, drift or a different comparison defeats the match, the source story ends with `option_resolved` and the new disagreement stands on its own. Retirement without transfer also uses the ordinary option ending. Never record both endings for the same period.

## 6. Corrected history and original admission remain separately readable

**Amends §§8.3, 13.3, 13.5, 13.8 and 13.11.** A valid correction may move the effective date of an existing proposal beyond the date its line closed to new issues. Verify the original identity, chronology and admitted directive against the account at admission. Reject a fresh ordinary issuance on the closed line under the existing rules. A correction MUST identify the original Assertion and meet the ordinary correction rules. It cannot make a new design choice.

Recompute the applicable previews, support, review boundaries and periods under corrected event time. Preserve the original decision, submitted evidence and requirements. Report the difference from its frozen basis as drift. A corrected proposal alone cannot issue a base statement, cancel a directive or release its duties. The same-format retry returns the original admission. A trusted restore must reproduce both accounts or return `admission_unverified`.

## Additional acceptance histories for §13.11

Ordered ticks stand for established effective instants. Use record perspective and literal comparisons. Each case begins in a separate project. Compare corrected results, exact evidence and ownership after reopening and after restoring a verified archive.

| ID | Records in admission order | Required observation |
|---|---|---|
| O55 | A at 3 supports seal and finish on one row. B at 4 requires only seal. Try a whole target and then a seal selector for B. | Reject the whole target. Accept the selector. A supports both units and B only seal. Withdrawing A leaves only seal supported. |
| O56 | An option requests connection at 1. Adopt at 4. Later import the builder's base connection effective at 2. | Capture at 4 with the builder's act at 2. Show drift and zero outstanding units. |
| O57 | Start connected at 0. Repeat O56 with an option disconnection and a base disconnection. | Capture at 4 with the disconnection at 2. Withhold capture if only missing data supports inactivity. |
| O58 | Specification says steel at 1. A proposes oak at 2. A sub-option takes that sole element at 3 and is directed at 4. | A resolves at 4. Hand over the matching conflict to directed work with the link to A at 2. Repeat with a changed opposing carrier and withhold transfer. |
| O59 | Proposal issued at 2, adopted at 4. Try a new issue at 5. Correct the original issue to 5 at tick 6. | Reject the new issue. The corrected preview omits the proposal at 4 and contains it at 5. Preserve the basis at 2, outstanding duty at 4 and visible drift. |

## Conformance and publication

**Amends §§10.5 and 13.11.** A claim for 0.3.0 also requires §14 validation, the six reads in clause 7.1, attributable detection, review and ongoing maintenance, exchange with original formats, and transition checks for every affected address. Apply the rules to base, design and participant frames. The optional agent is outside conformance.

The [draft comparison](Comparison.md) measures examples against one implementation. To publish the edition, provide executable cases for C01–C40 and O55–O59 including their variants, demonstrate independent reconstruction and cross-reader exchange, and publish failures and exclusions alongside the exact revisions tested.
