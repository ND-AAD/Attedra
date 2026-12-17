# Draft comparisons across reference versions

**17 December 2026** · [Amendments](README.md) · [§14 Chained assertions](Chained_Assertions.md) · [0.3.3 results](reference-0.3.3.json) · [0.3.4 results](reference-0.3.4.json)

**All eleven selected observations now match, up from four in 0.3.3.** The probes, expectations and case inventory are unchanged. This small set deliberately concentrates on unsettled behavior. It cannot establish full conformance or agreement between independent implementations. See the [verification report](../../CONFORMANCE.md) for the separate regression suites.

## Changes in 0.3.4

| Case | Observation after the fix | Additional checks |
|---|---|---|
| O56 and O57 | Prior connection and disconnection each capture at adoption. Both cite the builder's earlier act. | [Missing, superseded and tied evidence](../../conformance/test_option_gaps.py) |
| O58 | The last selected conflict hands over to the directed address with a predecessor. The source option resolves. | [Changed carrier and retirement](../../conformance/test_option_gaps.py) |
| D02 | The unversioned record retains 0.2.0 and contributes zero derived findings. | [Explicit activation, coequal origins, correction and replay](../../conformance/test_chain_formats.py) |
| D03 | The derived review retains the exact proof and its generated detection. | [Stale evidence, changed routes, hand-over, agent visibility and restore](../../conformance/test_chain_review.py) |
| D04 | Both before and after a heading-only issue the timer is 15 minutes short. | [Actual value reissue and historical headings](../../conformance/test_chain_units.py) |
| D05 | Length versus time stays incomparable with no conversion suggestion. | [Missing and unknown units](../../conformance/test_chain_units.py) |

O55, O59, D01 and D06 continue to match. The new reader records a detection with a typed review. Standalone import of a detection, a unified history for direct and carried work, and a general unit registry remain outside this implementation. An older wire archive without evidence of rule activation can fail [admission verification](../../conformance/NATIVE.md#rule-admission-and-replay).

## Baseline observations on 0.3.3

The option examples use [one project with ordered admissions](probe_options.py). The [chain examples](probe_chains.py) compare an oven timer with a recipe. The same reasoning applies to a door and its type detail. D01 and D03–D06 exercise the implementation's existing rule execution path. D02 tests whether the caller controls that choice.

| Case | Result | Observation on 0.3.3 |
|---|---|---|
| O55 · Partial support | Match | The second directive can take only the seal. After cancellation of the first, only the seal remains supported. A whole-row target for the second directive fails. |
| O56 · Prior connection | Gap | The builder's earlier connection appears in the base read and drift. The directive still shows an outstanding duty with no capture witness. The draft captures at 4 and cites the act at 2. |
| O57 · Prior disconnection | Gap | The inactive pair is visible, yet the duty remains open. The draft cites the actual disconnection, avoiding any need to reconnect and disconnect again. |
| O58 · Last selected element | Gap | Both histories change at tick 4. The source resolves and direct work ends with `option_resolved`. The directed story has no predecessor. The draft requires `handed_over` and the link back to tick 2. |
| O59 · Retimed proposal | Match | A fresh issue on the closed line fails. The correction changes the preview at 4, preserves the requirement and original proposal at 2, and exposes drift. |
| D01 · One author, two grounds | Match | One conflict has the same source twice, once for the oven and once for the recipe. |
| D02 · Origin format | Gap | The adapter reports 0.2.0. Native admission assigns 0.3.0 and finds a conflict. The draft keeps the old extension inert. This probe tests fresh admission only. |
| D03 · Review of a derived finding | Gap | The reconstructed chain period exists. The direct review interface returns `invalid_target` for its family. The draft requires an attributable detection and review of the exact proof. |
| D04 · Unit heading | Gap | The timer was 15 minutes short. A later issue changing only the heading makes the comparison unavailable. The draft retains the heading from the issue supplying the value. |
| D05 · Incompatible quantities | Gap | Length and time are incomparable. The reader also suggests normalization. The draft withholds this suggestion for incompatible quantities. |
| D06 · Cyclic support | Match | Two link indices and a back edge support one finding with distance one. The loop creates no extra ground. |

A match is limited to the observations in the JSON file. Negative variants, competing admissions, partial dates, participant visibility and archive replay for these histories need further fixtures. D03 tests the available family review path. The reference does not implement the full §14 detection and review exchange. The probes use the reference API and cannot establish agreement between independent implementations.

## Reproduce

Run from the repository root with Python 3.12 and the reference dependencies. Use the 0.3.4 checkout for the current results. To reproduce the baseline, use this draft with the 0.3.3 source from commit `bb4e8792ea432ff9d49a412802faf99af96033ee`. For another checkout, point `PYTHONPATH` at its `reference` directory. Neither command needs a running server, network or model.

```sh
python3 -B specification/0.3.0-draft/check_derivation.py
PYTHONPATH=reference python3 -B specification/0.3.0-draft/compare.py
```

The [static checker](check_derivation.py) reads C01 and the role table from the draft. It verified two sides, three hops, eight Assertion selectors, scope changes, all nine role combinations and paths up to 1,001 hops. A queue and a recursive SQLite query agreed on 200 seeded graphs in both input orders. Both begin with resolved inputs. This check cannot establish which temporal history is feasible.

The [comparison runner](compare.py) prints JSON with expected and observed values. Exit 0 means all eleven matched, as on 0.3.4. Exit 1 means at least one differed, as it does on 0.3.3. Exit 2 identifies an incomplete run detected by the runner. The saved results are evidence from one execution. They never select which differences to ignore.

## Next independent test

Give a second implementer the published base rules, amendments, §14 and case inputs. Withhold the reference outputs until their reader produces its own findings and traces. Start with identical rule-shaped records under the two origin formats, then repeat O56–O58 after changing admission order. Compare exact grounds, issuers, carried routes, reviewed evidence and predecessor links before comparing counts.
