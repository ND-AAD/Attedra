# Chained assertions in the reference implementation

The evaluator answers a coordination question. Which independent statements meet at this Item and property, what do they imply there, and exactly which submitted records connect them? It reads a resolved design. No derivation changes the underlying statements or qualifies as a response to a request.

## Try the issued example

Use Python 3.12 or later from the repository root. These commands work without a database or a model.

```sh
PYTHONPATH=reference:. python3 -B - <<'PY'
from examples.coordination import build
from attedra_ref.chain_history import report
from attedra_ref.chains import ChainEngine

design = build("issued")
result = report(design, "P", 3, property="acoustic_seal", items=["door-105"])
finding, = result["findings"]
assert finding["family"] == ["door-105", "acoustic_seal", "A-501", "spec-08"]
assert finding["distance"] == 3
assert [side["value"] for side in finding["sides"]] == [False, True]
for side in finding["sides"]:
    print(side["end"], side["value"])
    for index in side["route"]:
        hop = finding["support"][index]
        print("  via", hop["link"], "under", hop["rule"])
engine = ChainEngine(design.read(3), frame=result["frame"])
assert engine.chain_trace("door-105", "acoustic_seal")["findings"] == [finding]
PY
PYTHONPATH=reference python3 -B -m unittest discover -s conformance -p 'test_chain*.py'
python3 -B scripts/measure_chains.py --size 256 --fan-in 32 --depth 24 --repeat 3
```

On [the sample project](../examples/coordination.py), Detail A on A-501 says `false`. The specification states `true` for the class assigned to Room 12. The detail reaches Door 105 through its schedule link. The other side reaches it through the room's class and the door's room assignment. The comparison cites eight property selectors plus two structural Connection witnesses. No seal value was submitted on the door.

## Choosing a frame

Use [`chain_history.report`](../reference/attedra_ref/chain_history.py) for a dated design read. It resolves the selected design, participant distribution and order constraints before evaluation. See [the options profile](OPTIONS.md) for design terms. The lower-level [`ChainEngine`](../reference/attedra_ref/chains.py) takes a mapping of `Field` to nonempty tuples of `Position` supplied by [`Design.read`](../reference/attedra_ref/design.py). It assumes a native, validated, consistently resolved snapshot with exact origins. Supplying a cutoff, participant or design label alone cannot filter rows. Restrict access to all input evidence before constructing the engine. Outside-scope premises can remain visible in a report.

| Constructor argument | Meaning |
|---|---|
| `rows` | Already selected positions. Multiple candidates are unresolved alternatives. |
| `scopes` | Optional mapping of scope ID to an authoritative iterable of member IDs. Use a set or list. Omit to derive membership and its proof from active Connections. Each scope includes itself. |
| `frame` | Resolved context echoed in the answer. `scope` accepts a root ID, an Item reference or a member list. Omitting it allows every meeting place. `interpretation` and `interpretation_version` select comparison behavior. |
| `after` | Pairs of later and earlier `Quad` values for correlated choices. Construct a new engine if these constraints change. |
| `method` | `"queue"` for the incremental evaluator, `"sql"` for independent recursive SQL closure and proof recovery. |
| `max_candidates` | Positive limit on completed candidate snapshots, default 64. This is separate from graph depth. |

The rule below is a property's whole value. For a door pointing to its room, it carries the room's requirement to the door. The receiving door must be a member of P. Apply the receiver check separately at every hop, regardless of the requested report subset.

```json
{"@carry":{"scope":{"@ref":"item","id":"P"},"along":"room",
           "toward":"referrer","pairs":[["door_acoustic_seal","acoustic_seal","equal"]]}}
```

`referent` reverses the direction. `along` selects a submitted reference or a flat list of references. Null and empty lists have no targets. Repeated entries retain separate list indices. A mixed list is invalid as a whole and raises a scoped limitation. Membership alone never transports a value. A derived reference never instantiates a new link. Rules can disagree as direct values and each applies independently. `validate_values` checks rule shape, placement within ordinary values and numeric range. Full reference resolution, origin format, event time, authorization and write admission belong at the input boundary.

## Reading a result

| Call | Use |
|---|---|
| `chain_report(property=None, items=None)` | Compare all independent grounds meeting at the selected places. Both filters apply after closure. |
| `chain_trace(item, property)` | Inspect every side, even a sole contribution, all comparisons, disabled steps and proof graphs. |
| `reach(origin)` | Enumerate visible places reached from one exact `Selector` or its expanded Assertion reference. |
| `dead_ends(rule=None)` | Look for inputs with no active outgoing mapping under an applicable rule. Check exclusions and limitations before asking for a missing link. |
| `chain_gaps(property=None, items=None, inventory=())` | Inspect silent hops and open bounds. Supply explicit `(item, link_property)` pairs to test missing links. |
| `compare_chains(before, after)` | Compare two complete report envelopes with matching filters. For displaced option selectors use `chain_history.compare`. |
| `update(rows, scopes=None, frame=None)` | Validate and replace the entire snapshot, retaining prior scope and frame when omitted. Returns structural counters. |
| `delta(property=None, items=None)` | Compare the last two snapshots at potentially affected places. See the fallback rules below. |

A finding's `family` contains the meeting Item, property and sorted pair of sources. One source can make two independent claims. Each side keeps a distinct `ground`, exact `end` selector with option coordinate, all `origins`, role, raw value, time and shortest display `route`. Route indices address `support`. `proof.edges` are triples of predecessor state index, support index and destination state index. Each edge requires its predecessor, link, rule mapping and receiving membership together. Multiple incoming edges express alternative explanations. `basis` collects the distinct exact records including relevant headings and structural witnesses. Supplied membership maps omit structural witnesses and are unsuitable on their own for auditable detections.

Use `findings` once per distinct pair. `comparisons` also includes passing, compatible and limited pairs. The summary `status` gives precedence to conflict, limitation, ambiguity, gap and finally clear. Inspect all collections. A clear report with no pairs establishes no agreement. `complete` means the evaluation of these supplied rows finished without limitations. A gap or a fully enumerated ambiguity can occur in a complete report. `compare_chains` preserves uncertainty and distinguishes actual alignment from lost applicability. An ended route alone cannot prove alignment.

`equal` preserves the incoming role. `at_least` and `at_most` place corresponding bounds on plain values and preserve like bounds. Opposite bounds along one path stop propagation. Distinct grounds meeting with opposing bounds can still conflict. Ordered comparisons require a declared comparison scale. `ordinal` version `"1"` accepts exact dimensionless numbers. `duration-minutes` version `"1"` accepts `{"amount":1,"unit":"h"}`, `min` or a number with a matching `duration_unit` in its supplying issue. A missing, conflicting or invalid declaration limits the comparison. Plain pairs use typed equality unless a named equality interpretation applies. False is distinct from zero. Exact nonintegral decimals use `{"@decimal":"…"}` in result JSON. Preserve the originating selectors when round-tripping evidence.

### Duration evidence

The `duration-minutes` test profile looks up the heading on the issuance supplying each operand. Changing a heading alone cannot retag an older number. Preserve the result of `Design.read` when passing it to `ChainEngine`. A plain mapping copied without its issuance metadata can prove only headings still present in that mapping. An unresolved unit can prompt normalization review. A recognized non-time unit such as millimetres yields `not_comparable` without suggesting a conversion. This is a bounded fixture vocabulary. See the [duration tests](test_chain_units.py).

## Reviewing a derived disagreement

A reader can save the exact carried proof seen by a reviewer. Select all findings in the same local family. This example uses the issued North Quay design from above.

```python
from attedra_ref.design import Quad

family = tuple(finding["family"])
proof = [f for f in report(design, "P", 3)["findings"] if tuple(f["family"]) == family]
review = design.review(Quad("seal-review", "review-03", "chair", None),
                       3, "P", family, derived=True, expected_basis=proof)
assert design.exact(review).data["basis"] == proof
```

The reader recomputes the proof in the addressed frame. An incomplete or stale `expected_basis` fails with `stale_basis`. Without a selector, a local direct conflict takes precedence. Use `derived=True` for the carried family when both exist. Inherited work must be reviewed at its owner.

The generated detection records the evidence, responsible process and frame separately from the reviewer's act. A route-only change retains the earlier review with its original proof. Changed endpoints after review produce a related unreviewed episode. A new coordination agent can inspect the applicable review through the work read. This profile maintains separate direct and chain histories and supports reviews in the literal record frame. See [proof and replay tests](test_chain_review.py).

## Correctness and adversarial cases

A place is an Item and a property. A state consists of a ground position, place and role. The ground is fixed across transport. Both algorithms attach only existing submitted or selected required grounds to the initial frontier. Every step is justified by a compiled mapping. Induction on path length covers every finite permitted derivation. Since there are only three roles, at most `3GP` distinct states exist for `G` grounds and `P` places. One cycle can yield infinitely many walks without creating infinitely many states. Distance, path and support IDs stay out of the state key.

The queue processes each newly reached state once while retaining every valid incoming edge. The [SQLite checker](../reference/attedra_ref/chain_oracle.py) instead computes a recursive `UNION` over distinct state keys and joins those states back to indexed hops, recovering duplicate and cyclic evidence. It then traverses the recovered proof arcs by layer for shortest witnesses. Its role logic is implemented in SQL. Both methods share frame resolution, graph compilation, pairing and output construction. Differential agreement tests the closure and proof relation. Independent expected examples exercise the shared code.

* **Cycles and route convergence.** A withdrawn sole ground cannot be kept alive by a cycle. Two routes to the same ground, role and place give one side with two proofs. A shorter path may disappear while another still proves the same side. An inherited mark requires identical final mappings on both sides and strictly decreasing distances.
* **Correlated ties.** Several issues may supply the same value. A feasible last issue can win a property without requiring all equal-valued issues to come last. For competing whole issues, each candidate winner adds precedence edges from the losing Assertions, shared across subjects of that issue. A cycle invalidates that combination. Candidate-dependent findings stay ambiguous. The cap discards partial enumeration. Where only ordinary scalar positions vary, unrelated reachable components remain usable with explicit limitations at affected places. Structural ties exceeding the cap can limit the whole query. The cap bounds completed candidates, while the number of rejected partial orders can still grow exponentially. Treat this finite implementation as a reference for bounded inputs.
* **Incremental deletion and insertion.** Any path changed by a graph edit has a first changed hop. The unchanged prefix reached its input in the old graph. Invalidate every previously reaching ground at the start of a hop in the symmetric difference and rebuild each such ground from scratch. New grounds start fresh, deleted grounds vanish and a change of rule eligibility invalidates that ground. Reuse other traversal shapes and read values and exact evidence from the new snapshot. This handles support loss even if the reachable state count stays fixed.
* **Focused deltas.** Start with changed positions and destinations of changed link or rule evidence. Follow outgoing mappings in both the old and new graphs. Compare only the resulting places within the caller's filters. `changed_items` is a conservative list of revisited Items. A focused delta excludes unchanged places, including their persisting findings and gaps. It supplies no project-wide totals. A frame change, scope edit, unit heading edit, nonliteral or ordered comparison, invalid link, unresolved or limited selection triggers a full comparison. In that case `changed_items` and `examined_places` are null. Keep the engine within one visibility boundary and serialize access to each instance.


## Reading an ending

An unresolved whole-issue order leaves the period unsettled. A passing maximum cannot establish that a lost minimum was satisfied. A withdrawn endpoint and the loss of the route to it have different causes. Inspect the period evidence for the specific act. An identical reissue updates its exact trace without creating a new detection. A malformed forward reference limits comparisons at potential receivers and dependent places, including reachable places in another scope.

### Ownership through adoption

An option can introduce a conflict that belongs to the directed design once it is adopted. When the conflicting carriers match, the earlier period ends as `handed_over`. A receiving period created at the same tick records the earlier address and beginning in `related`. The same test applies at capture by a base issue. A sub-option taking the disputed carrier inherits matching work from its source. When adoption of the final element resolves the source option, its matching story can still end as `handed_over` with a link from the new directed story. An identical value from different evidence cannot transfer an old review. See the [handover and restore checks](test_chain_handover.py).

## Independent order check

The [order test](test_issue_order.py) enumerates permissible whole-issue sequences without calling the Attedra resolver for its expected answers. It updates sparse fields, follows the selected detail and compares the resulting seal values. Both evaluators must agree with the expected possible findings and exact supporting selectors. An order on one subject constrains the rest of that issue even if the first subject already has a unique visible value. An exact withdrawal remains tied to its original issue during this comparison.

The [direct and joint order checks](test_whole_issue.py) use the same 164 schedules. A whole issue is identified by effective tick, source and context. Subject and option still identify distinct assertions within it. Order can propagate through a visible intermediate issue. A contradictory cycle of issues raises `inconsistent_order` atomically. When a statement is withdrawn, its original issue still determines which positions were possible.

This finite study uses a door and two possible details. It does not establish a bound for arbitrary graphs or corrections.

## Cost model

These bounds apply to one settled candidate using the queue, with bounded identifiers and values and expected constant-time hashed lookups. Multiply by the number of candidates and account separately for possible-order search. Long payloads add parsing, canonicalization, copying and comparison costs.

| Stage | Work and storage |
|---|---|
| Resolve and compile | Resolution precedes the benchmark. With `N` resolved positions, `H` active hops and `J` attempted rule, link, list-entry and mapping combinations, compilation includes `O(N log N + J + H log H)` for indexing, joining and deterministic order. Every distinct structural scope traverses its reachable Connection graph once. Each malformed link diagnostic may additionally traverse the downstream graph. |
| Close | Let `W ≤ 3GP` count reached states and `T ≤ 3GH` count outgoing steps examined. Queue traversal costs `O(W + T)` time and at most that much extra space for states and incoming proofs. Sorting received sides adds `O(Σ kᵢ log kᵢ)` for `kᵢ` sides at each place. SQL incurs additional indexing, duplicate elimination and sort costs. |
| Compare | A full report scans and sorts places and tests up to `Σ kᵢ(kᵢ−1)/2` unordered pairs. Distinct grounds with pairwise conflicts force quadratic output even with one hop. Reusing an identical comparison reduces the number of test executions. It leaves the number of logical pairs unchanged. |
| Explain and deliver | Add the sum of proof subgraphs traversed per finding, including membership evidence and checks on incoming steps. One explanation can touch every state and edge of both grounds. Repeated evidence across findings is repeated work. A chain of length `d` with findings at every intermediate place can emit `Θ(d²)` witness steps. Delivering `B` bytes costs at least `Ω(B)` time and the current complete in-memory JSON encoding needs `O(B)` space. |
| Update | Revalidation, snapshot copying, sorted indexes, hop comparison, impact detection and rebuilding the received-state index still scale with total snapshot size. Recompute closure only for dirty grounds. A focused comparison uses affected places and their local comparison and proof costs plus the caller's filter construction. Both snapshots may reside in memory together. A shared edit can affect every place. |

The linear traversal bound applies to the reached **state graph**. A dense cyclic input can have `Θ(GP)` states, `Θ(GH)` proof arcs and `Θ(PG²)` pairs. Proof expansion can dominate all three. A queue benchmark alone cannot predict the latency of delivering every conflict.

## Measurements

[`measure_chains.py`](../scripts/measure_chains.py) uses synthetic resolved designs and supplied scope maps. It checks each post-edit full report against fresh evaluation, then checks the focused difference against the full difference, including lost support. The local edit removes one receiver's private link. The shared edit switches the upstream link serving every receiver. The delta counts both snapshots. Timings below are medians of three runs on CPython 3.12.13, Darwin arm64. These observations exclude design resolution, database I/O and model calls. The script also reports encoding separately. Timing varies with load.

| Receivers | Edit | Walks reused | Traversal steps examined | Places in delta | Pairs in delta | Update ms | Delta ms | Full report ms | Delta bytes |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 32 | Local | 131 / 132 | 0 | 1 | 4 | 1.758 | 0.558 | 6.135 | 12,947 |
| 32 | Shared | 130 / 132 | 33 | 32 | 188 | 1.907 | 20.469 | 7.999 | 598,234 |
| 128 | Local | 515 / 516 | 0 | 1 | 4 | 6.828 | 0.532 | 25.385 | 12,947 |
| 128 | Shared | 514 / 516 | 129 | 128 | 764 | 6.888 | 90.682 | 31.296 | 2,436,407 |
| 256 | Local | 1,027 / 1,028 | 0 | 1 | 4 | 14.607 | 0.608 | 57.281 | 12,947 |
| 256 | Shared | 1,026 / 1,028 | 257 | 256 | 1,532 | 14.901 | 206.266 | 69.046 | 4,896,824 |

Zero traversal steps means the invalidated ground is now isolated. The 256-receiver local full report took a further 21.058 ms to encode its 4,913,930 bytes. The shared delta was more expensive than one full report because it evaluates both snapshots and compares the proofs. Request a single current report when the application only needs current state.

| `--size` | `--fan-in` | Pairs at one receiver | Fan-out findings / test executions | `--depth` | Diamond routes | Retained support hops |
|---:|---:|---:|---:|---:|---:|---:|
| 32 | 8 | 28 | 32 / 1 | 8 | 256 | 32 |
| 128 | 16 | 120 | 128 / 1 | 16 | 65,536 | 64 |
| 256 | 32 | 496 | 256 / 1 | 24 | 16,777,216 | 96 |

Each diamond stage forks and rejoins. All `2ᵈ` routes support one finding with `4d` retained steps. In the fan-in case the 496 distinct conflicting pairs produced 2,608,308 bytes despite a single compiled hop. Counters are more useful regression checks than machine-specific latency thresholds.

## Evidence and remaining limits

[The snapshot tests](test_chains.py) cover three-hop evidence, direct claims, a 1,001-hop route with cyclic support, deletion, list replacement, rule disagreement, validation, all role compositions, typed comparisons, correlated ties, scope changes, participant reads, design combinations, projections, requests and grouped reporting. Seed 3012 compares 100 changing snapshots across incremental, fresh queue and SQL runs. Seed 3103 compares 32 focused updates with full differences. [History tests](test_chain_history.py) separately exercise option histories, displacement and the issued-to-captured example.

This profile covers chained comparisons only. Admission, corrected event order, option history, participant visibility, durable periods, protection of reviewed work and agent authorization require their respective layers. Resolved positions alone cannot reconstruct omitted event history or prove every possible temporal ending. A single frame selects one comparison interpretation. Exact named normalization histories and cross-project release decisions must be resolved by callers. The SQL checker uses ephemeral SQLite over compiled relations. It cannot independently verify the shared design resolver or database transactions. Generated tests sample finite histories and give no general proof of conformance or production capacity.

