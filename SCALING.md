# Where the coordination cost goes

A designer changes one threshold detail. The practical question is which openings and outstanding decisions now need checking. Four different numbers matter. How many records have to be inspected? How many comparisons are genuinely different? How many conclusions must be returned? How much evidence does the reviewer need now?

## A worked example

Door 105 uses Detail A. The drawing says there is no seal. Room 12's class calls for one. Door 106 also uses Detail A, but its transfer-air requirement calls for no seal. A change to Detail A must reach both doors. Reassigning only Door 105 to Detail B should leave 106 alone. The first option moves a problem. The second solves the local acoustic disagreement in this example. The unrelated finish conflict at Door 102 survives both.

Blindly checking 10,000 doors against 10,000 requirements would generate 100 million possible pairs. A plan link, a classification link and a detail link per door give a different workload. With a bounded number of applicable rules and sources, indexed traversal and comparison can be proportional to the actual doors and links. A rule that couples everything can destroy that advantage. The data model needs explicit, sourced rules because connectivity alone says little about what must be compared.

## What can and cannot be reduced

| Source of work | Cost and unavoidable output | Response in the reference implementation |
|---|---|---|
| Reachable facts | For one ground, traversal is bounded by reachable states and transitions. A state includes place and comparison role. For G distinct grounds on V places and E instantiated directed hops, the loose bound per candidate is O(G × (V + E)) with a fixed role count. | Index by link property, propagate a fact once per distinct state and retain supporting edges. Cycles terminate. On edit invalidate both old and new dependencies. An alternative path may still support the conclusion. |
| Branching and rejoining | Twenty successive two-way forks give 1,048,576 routes. Enumerating every route would have exponential output. | A proof graph retained all 80 steps in that case. Show a short witness first and allow inspection of the other incoming evidence. A request to enumerate every route would remain expensive. |
| Many sources at one place | At k sides there can be k(k−1)/2 unordered pairs. At 32 independent, mutually incompatible sides this is 496 findings. Across all places, pair scanning costs O(Σ kᵢ²). | Compare only sides at a common place. Cache repeated tests and group common consequences. Full findings and citations still cost at least their output size. Grouping after enumeration alone cannot fix a dense comparison. |
| One shared detail | A change that really affects N doors takes at least Ω(N) to list each affected door. | Reuse the actual equality test when inputs agree. Keep the N individual witnesses. Use a focused change report on a local edit. |
| Options and tied orders | B independent binary choices give 2ᴮ combinations. Chronological ties can also multiply the feasible histories. Combining every property independently can invent impossible situations. | Evaluate the issued design, directed commitments, active lines and explicit previews. Respect correlation between fields from one issuance. Bound candidate exploration and mark unfinished results. The queue evaluator defaults to 64 candidates. The prototype does not solve arbitrary option optimization. |
| Historical edits | A change in the past may affect every later boundary and every dependent design. An overturned premise can uncover a conflict nobody previously cited. | Retain original admissions, freeze accepted differences and rebuild corrected periods. A removal plan compares both histories. PostgreSQL serializes writers. Incremental maintenance can reuse an earlier prefix. Full audit replays the account. |
| Explanations | A compact derivation can still produce a large report when proofs are repeated for each receiver. | Ask for a focused difference, a family or a single trace. Use the model to request evidence. Keep the comparison and standing calculation deterministic. |

## Incremental updates in 0.3.0.dev2

The [maintenance experiment](conformance/MAINTENANCE.md) separates admissions loaded from effective dates evaluated. With 1,000 unrelated base facts, one local edit loaded 84 of 1,085 prior admissions and evaluated 2 of 22 history steps. In a separate 32-date case an early insertion needed 68 of 70 steps. A dense reachability graph or early correction can still require a full account. The earlier measurements below describe the development baseline.

## Measurements on synthetic records

These are examples from a single arm64 Mac with CPython 3.12.13, not service guarantees. Re-run on representative histories before choosing capacity targets. [The chain guide](conformance/CHAINS.md) provides the algorithm details, more sizes, counters and cross-checks.

```sh
python3 -B scripts/measure_chains.py --size 400 --fan-in 32 --depth 20 --repeat 3
bash scripts/run_conformance.sh --measure-native
```

In a 400-receiver test with 1,604 input rows, the local edit removed one link and the shared edit changed a common relationship. Timings below are medians of three runs. The delta compares before and after. The full report describes the new state only.

| Work | Local edit | Shared edit |
|---|---:|---:|
| Reused traversals | 1,603 | 1,602 |
| New traversal steps across edges | 0 | 401 |
| Places revisited for the delta | 1 | 400 |
| Comparisons across both snapshots | 4 | 2,396 |
| Validate and update supplied snapshot | 28.1 ms | 47.4 ms |
| Compute delta after update | 0.8 ms | 435.0 ms |
| Encoded delta | 12,947 bytes | 7,664,792 bytes |
| Compute full current report after update | 117.8 ms | 113.4 ms |
| Encode full current report | 39.9 ms | 40.5 ms |

Zero new edge traversals means the removed link left its ground isolated. The update still scanned the supplied snapshot. The local delta cost excludes both the update and JSON encoding. A global change can make the delta more expensive than one full current report. Request the result the reviewer actually needs.

The database experiment added unrelated assertions at one existing tick of the North Quay case. It used disposable PostgreSQL 18.6 schemas, one initial batch and one audit per size. Each lookup and detached replay is a median of five runs. The same six chain and three direct intervals were returned at every size. Query plans can vary at small sizes.

| Extra rows | Exact quad | Recorded history | Replay snapshot | Initial batch | Full audit |
|---:|---:|---:|---:|---:|---:|
| 0 | 1.06 ms | 4.39 ms | 27.74 ms | 159 ms | 157 ms |
| 100 | 1.21 ms | 3.26 ms | 47.79 ms | 325 ms | 326 ms |
| 1,000 | 1.33 ms | 2.44 ms | 282.35 ms | 1,852 ms | 2,475 ms |

The indexed reads remained small. Replaying unrelated records grew markedly. The test adds no distinct effective dates, so it understates the work in a long, frequently revised project. These early implementation measurements precede a refinement to inherited route ownership. They serve as a development baseline.

## Continuing work after the first two optimizations

1. **Narrow connected reads.** Extend persisted reverse keys with precise validity intervals and work addresses. On a change take the union of old and new reachability. Include negative dependencies such as a suppressed route, withheld communication, missing link or newly eligible source. Keep the full rebuild as an oracle. Compare complete evidence after each randomized mutation.
2. **Generalize convergence.** The prototype proves early termination only for restricted superseded backfills. Stop only when issuances, outstanding duties, evidence, inherited ownership and derived state converge with the previous history. Never invalidate a frozen decision merely because new information was backdated. Reassess drift separately.
3. **Separate detection from enumeration.** For a yes/no equality question, bucket comparable positions by typed normalized value, retaining all sources. For a scalar bound use the tightest eligible lower and upper limits if that answers the question. Expanding each offending pair remains necessary for an exhaustive report. Validate grouping against full pair results, including units, unknowns and same-source rules.
4. **Factor the design choices.** Build an interaction graph from overlapping reachable properties, parent dependencies, structural acts, shared requirements and histories. Solve independent components separately only after proving that a change cannot introduce a link between them. Recheck that partition on edits. When asked to optimize, specify objectives, bounds and a stopping rule. Report alternatives that were never evaluated.
5. **Measure worst cases deliberately.** Track input size, affected states, time boundaries, competing sides, candidates explored, discarded work, bytes returned, lock wait and peak memory. Favor a complete answer for a narrow scope over a silent partial answer for the whole project. Keep loads involving broad shared details and deep backfills in the release tests.

