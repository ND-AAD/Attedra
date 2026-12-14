# What a 0.3.3 reader recovers under the draft

**14 December 2026** · [Proposed amendments](README.md) · [§14 Chained assertions](Chained_Assertions.md) · [Expected and observed results](reference-0.3.3.json)

**Four of eleven selected observations matched.** These examples deliberately concentrate on unsettled behavior. The ratio cannot estimate overall conformance. The [0.3.3 verification report](../../CONFORMANCE.md) measures a separate suite against the published specification and the reference profiles.

The most consequential difference for an archive importer is D02. A writer can provide an ordinary record in the older quad format and get a derived disagreement based on an extension the writer never activated. Preserve the original format and require an explicit choice before interpreting these rules.

## Observations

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

A match is limited to the observations in the JSON file. Negative variants, competing admissions, partial dates, participant visibility and archive replay for these histories need further fixtures. D03 tests the available family review path. The reference lacks the full §14 detection and review exchange. The probes use the reference API and cannot establish agreement between independent implementations.

## Reproduce

Run from the repository root with Python 3.12 and the reference dependencies. To reproduce the saved observations use the 0.3.3 source from commit `bb4e8792ea432ff9d49a412802faf99af96033ee` and this draft. For another checkout, point `PYTHONPATH` at its `reference` directory. Neither command needs a running server, network or model.

```sh
python3 -B specification/0.3.0-draft/check_derivation.py
PYTHONPATH=reference python3 -B specification/0.3.0-draft/compare.py
```

The [static checker](check_derivation.py) reads C01 and the role table from the draft. It verified two sides, three hops, eight Assertion selectors, scope changes, all nine role combinations and paths up to 1,001 hops. A queue and a recursive SQLite query agreed on 200 seeded graphs in both input orders. Both begin with resolved inputs. This check cannot establish which temporal history is feasible.

The [comparison runner](compare.py) prints JSON with expected and observed values. Exit 0 means all eleven matched. Exit 1 means at least one differed, as it does on 0.3.3. Exit 2 identifies an incomplete run detected by the runner. The saved results are evidence from one execution. They never select which differences to ignore.

## Next independent test

Give a second implementer the published base rules, amendments, §14 and case inputs. Withhold the reference outputs until their reader produces its own findings and traces. Start with identical rule-shaped records under the two origin formats, then repeat O56–O58 after changing admission order. Compare exact grounds, issuers, carried routes, reviewed evidence and predecessor links before comparing counts.
