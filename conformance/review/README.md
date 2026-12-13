# Independent review of the pre-release builds

> **13 December 2026 · Historical results.** The findings and code line numbers below refer to the five snapshots in the original matrix. The two 0.2 snapshots predate the 0.2.0 release fixes. The 0.3.0 implementation addresses the 32 failing methods in dev2. See the [current verification report](../../CONFORMANCE.md) and [results for all 69 methods](../review.results.json).

12 December 2026 · [Test matrix and digests](matrix.json) · [Runner](run_review.py) · [Reproduction](#reproduction)

**Keep 0.3.0 in development.** A comparison can say that a conflict is clear when a valid sequence of the same issues still produces disagreement. The false ending survives database recovery and passes the audit. The proposal host can also issue against an approval whose original task expired. Hold automated clearance, external model handoff and proposal issuance until those paths pass the independent checks.

**Use 0.2.0+review.1 for evaluation only.** The original can delete evidence with a surviving citation. Both 0.2 builds can admit duplicate milestone ordinals under an older caller snapshot and can hide a competing removal in the directed design. Keep a READ COMMITTED writer and a separate review of outstanding removal duties while these remain open.

The [common specification](../../Attedra_Specification.md) and [design options](../../Design_Options.md) are byte-identical across all five verified source archives. Both define version 0.2.0. There is no final 0.3.0 package in the reviewed material. The principal 0.3 target is **0.3.0.dev2**. Its 507 manifest entries matched the working tree before this review. The earlier development build and two corrected snapshots distinguish existing problems from regressions.

## Results

Every package passed its own unit and integration suite and all 427 base fixtures. Every applicable development build also completed 427 legacy-to-quad-to-legacy copies. The independent suite deliberately tests additional behavior and proposed requirements. Each failing method counts once. Several can expose the same defect, and the suite deliberately concentrates on edge cases.

| Verified package | Original checks passed | Base fixtures passed | Independent pass | Fail | Skip |
|---|---:|---:|---:|---:|---:|
| 0.2.0 | 43 | 427 | 11 | 5 | 5 |
| 0.2.0+review.1 | 62 | 427 | 14 | 2 | 5 |
| 0.3.0.dev1 | 159 | 427 | 34 | 35 | 0 |
| 0.3.0.dev1+review.1 | 195 | 427 | 37 | 32 | 0 |
| 0.3.0.dev2 | 228 | 427 | 37 | 32 | 0 |

There were no test execution errors or blocked fixtures. For 0.2 the review runner selects 21 common methods. Five require later history, sequencing or participant APIs and explicitly skip. The 48 chain, coordination and native methods run on 0.3 only. Two separate runs of the full independent suite against the working tree produced the same JSON as the dev2 archive. The 32 failed methods on dev2 include 34 failing assertions reported by unittest because two methods each fail in two subcases. The corrected dev1 and dev2 have the same failing methods. No new failure specific to incremental maintenance was isolated.

### Evidence by area on dev2

| Test file | Pass / run | What it checks independently |
|---|---:|---|
| [Common rules and base Session](test_review_base.py) | 8 / 9 | Decimal limits at low arithmetic precision, typed equality, 81 interval pairs, all six arrival orders of sparse statements, corrected cutoffs, recorded and derived listings, deletion and isolation. |
| [Adapter and decisions](test_review_decisions.py) | 7 / 12 | Eleven legacy control names, nested references, 384 arrival order × cutoff × selection cases, exact origins, shared duties, stale admission, four visibility combinations and addressed periods. |
| [Chains](test_review_chains.py) | 8 / 15 | All 64 directed graphs on three vertices without self-loops, two link encodings, both engines, shortest paths and the full set of supporting arcs. Includes scope, distribution, caps, corrections, ties and causes. |
| [Native storage](test_review_native.py) | 4 / 17 | Typed and wire calls, reconstruction of exact duties, interrupted restore, inconsistent archives, cross-project histories after cold commits and persistence of an ambiguous comparison. |
| [Coordination](test_review_coordination.py) | 10 / 16 | All six study stages, bounded tool calls, ambiguous identifiers, proof paging and Unicode excerpts, stale drafts, revocation and PostgreSQL approvals. Synthetic accounts and a scripted callback only. |

The fixture inventory contains **5,493 steps**, including **2,113 explicit reads** across 18 read names and **309 expected rejections**. No fixture opts out of the final transition check. All nine §10.2 validation identifiers occur in fixture metadata. Invariants I-1, I-2, I-3 and I-9 have no explicit invariant tags. Several have related tests, including storage uniqueness and acts. Tag presence alone cannot demonstrate rule coverage. The compatibility copies test legacy semantics and recovery, while native assertions use a separate profile.

## Findings that block release

### 1. Both evaluators discard a feasible disagreement

[Whole-issue enumeration](test_review_chains.py#L171) · [Period check](test_review_chains.py#L186) · [Database and restore](test_review_native.py#L333) · Draft §§4.4, 8.4 and C16

At tick 1, the plan says false and points to detail X, which says true. A conflict opens. At tick 2 the same source issues three records at an unordered instant. Each record supplies both fields.

| Last whole issue | Link | Plan seal | Referenced seal | Outcome | Feasible orders |
|---|---|---|---|---|---:|
| A | X | false | true | Conflict | 2 |
| B | X | true | true | Agreement | 2 |
| C | Y | false | false | Agreement | 2 |

All six explicit orders give the right individual answers. With order unspecified, the queue and SQL evaluators both return `clear` in all six import orders. The earlier conflict ends at tick 2 with `carry_ended`. Both a reopened and a restored native account return an empty audit. The correct result is ambiguous, with witnesses for both outcomes and no definite ending.

[Design._collapse](../../reference/attedra_ref/design.py#L94) groups equal values before [candidate selection](../../reference/attedra_ref/chains.py#L1137). The latter requires every origin in a winning group to follow every losing origin. Choosing X and false would require B after C for the link and C after B for the value. A alone can win both fields. Enumerate whole-issue winners under the partial order before coalescing equal outcomes. Retain each witness through history and archive checks. If a resource cap prevents enumeration, report the affected comparison as limited.

### 2. Task expiry and revocation do not reliably end access

- [Revoked callback](test_review_coordination.py#L237). After a successful tool call the test revokes the grant. [The model loop](../../reference/attedra_ref/agent.py#L443) delivers the completed transcript to the callback again before its next permission check. The final response says unavailable, but delivery already happened. Check the live grant immediately before every provider call and stop when the menu reports denial. The demonstration used no external provider.
- [Expired approval](test_review_coordination.py#L303). A one-second task expires under an injected monotonic clock. Its original handle is refused. Rebuilding the identical draft under a fresh task allows issuance with the old request key and digest. [The ledger](../../reference/attedra_ref/agent_issuance.py#L91) records a separate 15-minute lifetime and [issuance](../../reference/attedra_ref/agent_issuance.py#L111) checks the new task. Enforce the [earlier expiry promised by the host](../AGENT.md#L157), including grant and store generation, under the same transaction as first issuance. Keep retrieval of an already committed receipt idempotent.

### 3. Confirmation can remove a newly created record

[One-use plan](test_review_native.py#L192) · Common §§8.5.4–5

The native writer removes an eligible tail record. Recreating the identical quad, value and tick recreates the admission hash. The consumed plan succeeds a second time. [Confirmation](../../reference/attedra_ref/native.py#L768) compares content and head without checking that this particular plan is still live. Issue a fresh, one-use identifier and consume it on confirmation, cancellation or stale validation. Keep plan lifecycle separate from removed payloads. The original 0.2 deletion problems below have a different cause.

### 4. Same-tick order changes which obligations the system says are finished

- [O54](test_review_decisions.py#L225). A pine issue explicitly follows oak at the same tick. Withdrawing the older oak later makes the system drop pine and report the withdrawal duty captured. Pine must remain current and the duty must remain open. [Supersession](../../reference/attedra_ref/design.py#L398) compares ticks only.
- [O52](test_review_decisions.py#L241). A same-tick restoration explicitly following a whole removal is visible as oak but its directive remains accepted. [Capture](../../reference/attedra_ref/design.py#L440) requires a strictly smaller tick. Use the same explicit sequence relation for supersession, removal barriers and capture. Keep genuinely unordered outcomes uncertain.
- [Competing removal](test_review_decisions.py#L189). This affects **all five packages**. A removes then restores oak. B independently requires removal. The requirement read sees a conflict, yet the directed view returns only oak. [Projection and composition](../../reference/attedra_ref/design.py#L504) merge removal origins before applying A's exception. Apply the exception per directive, then combine the surviving candidates, including B's empty side.

### 5. A stale caller transaction can commit duplicate milestones

[Two-writer reproduction](test_review_base.py#L248) · Common §§4.3.2, 10.2.3

In every build a caller first takes a REPEATABLE READ snapshot. A second connection commits ordinal 4. The first connection can then create a second milestone at ordinal 4 on the same schedule. A third connection sees both records. [The base writer lock](../../reference/attedra_ref/writes.py#L146) serializes writers in dev2, but it cannot refresh a pre-existing fixed snapshot. Reject unsupported caller isolation before validation, as the native writer does, or enforce corrected uniqueness with a concurrency protocol that forces a retry. Cover both fresh and previously opened transactions.

## Remaining findings and proposed corrections

These tables complete the list of failing methods. References to the draft concern proposed 0.3 behavior. The published profile explicitly limits several operations. A failed draft case is a gap to close or document before adopting that contract.

### Storage, interchange and verification

| Check | Observed behavior | Recommended correction |
|---|---|---|
| [Missing property](test_review_native.py#L65), §§2.4.3, 10.2.2 | The wire path refuses a reference to `hinge` on a record carrying only `finish`. The typed path accepts it. | Share [selector validation](../../reference/attedra_ref/native_wire.py#L242) with [typed writes](../../reference/attedra_ref/native.py#L470), including nested selectors. |
| [Broken replacement](test_review_native.py#L72) and [newly referenced Item](test_review_native.py#L78), §§8.3, 10.2.2 | A correction introduces an absent assertion reference. A replacement link to a new Item appears in the derived position without an Item row. | Validate the decoded replacement as a statement and collect all identities before [packing the correction](../../reference/attedra_ref/native.py#L196). Validate the surviving inventory during recovery too. |
| [Ordinary Connection reference](test_review_native.py#L88), §10.2.2 | A note can cite a pair that never existed. | Require an existing pair for ordinary references. Only the appropriate creation act may establish it. |
| [Inactive pair](test_review_native.py#L92) and [wire lifecycle](test_review_native.py#L97), §§8.6, 10.2.8 | A disconnect before the first connect succeeds. A valid disconnect using `@targets` fails with `invalid_control`, so the positive lifecycle test stops there. | [The typed API](../../reference/attedra_ref/design.py#L297) takes a boolean. [Wire dispatch](../../reference/attedra_ref/native_wire.py#L210) omits the standard reconnect branch. Resolve distinct connect, disconnect and reconnect operations against the selected event-time state. |
| [Members as a set](test_review_native.py#L111), §§13.2, 13.11 | After AB, retrying BA or AAB at the same registration quad returns `occupied`. | Normalize selection membership before [wire replay comparison](../../reference/attedra_ref/native_wire.py#L227). Preserve ordering for ordinary arrays and ordered evidence. |
| [Withdrawal target](test_review_native.py#L134), §13.2 and O46 | A partial choice takes a local assertion and its withdrawal. The required withdrawal points to the option-only carrier even though the duty is on issued base. | Retain the option act in `from`, freeze the precise base carrier in `act.target`, and use that same rule for [serialization](../../reference/attedra_ref/native.py#L92) and [validation](../../reference/attedra_ref/native_wire.py#L54). |
| [Generated selector](test_review_native.py#L156), §§13.3, 13.6 | The exact generated expectation in `@requires` resolves with the right value, but releasing that selector returns `invalid_target`. The internal duty uses a numbered selector on the directive instead. | Make [generated identity](../../reference/attedra_ref/native.py#L51) reversible across record, outstanding, adoption and release calls. Keep any internal alias private. |
| [Carry format](test_review_native.py#L170), draft §§3.3, 11.1 | A native carry proposal is tagged 0.3.0. Its generated expectation with the same value is [tagged 0.2.0](../../reference/attedra_ref/native.py#L239), where it would be an inert extension. | Derive the format from the content and placement of each generated record. Test it with a format-aware reader. |
| [Incomplete inventory](test_review_native.py#L231), §13.11 | Removing the Connection row invalidates the original digest, as intended. Supplying the correct digest of that already inconsistent inventory allows [restore](../../reference/attedra_ref/native_archive.py#L100) with an empty audit. A connect act still supplies live adjacency. | Reconcile all required Item and Connection rows against replay before committing. The test distinguishes checksum rejection from semantic validation of a trusted but incomplete export. |

### Work history and comparison

| Check | Observed behavior | Recommended correction |
|---|---|---|
| [Rival transfer](test_review_decisions.py#L265), §13.6 | Accepting oak transfers both oak and rival steel to directed work. The rival should end as `option_not_taken`. | Match [handover](../../reference/attedra_ref/design_history.py#L184) on both effective positions, carriers and interpretation. Only the selected story can be the predecessor here. |
| [Withdrawal evidence](test_review_decisions.py#L253), §§7.2.6, 13.6 | Adding an unrelated zero-duty directive at the same tick changes the recorded cause from withdrawal to alignment and substitutes the directive for the withdrawal. | Resolve targeted withdrawals before [fallback selection](../../reference/attedra_ref/design_history.py#L113). Require causative records for each family. |
| [Lost minimum](test_review_chains.py#L284), draft §§7.4, 8.5 | A value of 30 fails a minimum of 35 and passes a maximum of 35. Withdrawing the minimum yields `alignment` in both the delta and period. The maximum already passed. | Use the failed role and test as well as [the endpoints](../../reference/attedra_ref/chains.py#L1228). Require positive evidence of a newly passing comparison. This case is lost applicability and `carry_ended`. |
| [Scope of uncertainty](test_review_chains.py#L298), draft C07 | A malformed list in P limits a finish report for unrelated Q. | Constrain [diagnostics](../../reference/attedra_ref/chains.py#L285) to the affected roles, properties and reachable receivers, including for forward links. |
| [Identical reissues](test_review_chains.py#L308), draft C27 | Twenty unchanged reissues generate twenty support changes. | Compare [semantic support](../../reference/attedra_ref/chain_history.py#L408) independently of changing trace selectors. Refresh exact trace evidence without creating detections. |
| [Endpoint withdrawal](test_review_chains.py#L318), draft §8.5 | Withdrawing the ground statement gives `carry_ended` even though the link remains. | Distinguish the [loss of a ground](../../reference/attedra_ref/chain_history.py#L383) from loss of a mapping or route. Cite the withdrawal and return `withdrawal`. |
| [Retirement evidence](test_review_chains.py#L325), draft §8.5 | A cost statement at the retirement tick appears as a cause of a seal clearing's end. | Limit [the initial event batch](../../reference/attedra_ref/chain_history.py#L249) to relevant premises for retirement as for other endings. |

### Coordination interface

| Check | Observed behavior | Recommended correction |
|---|---|---|
| [Colliding preview names](test_review_coordination.py#L78) | A hardware-only option named `seal-B+colour` receives an acoustic recommendation when the combination of `seal-B` and `colour` is added. | Key [frames](../../reference/attedra_ref/agent.py#L92) by typed member tuples or opaque handles. Enforce exact equality between the displayed selection and the reviewed package. |
| [Duplicate label](test_review_coordination.py#L60), AG12 | Two options named Scheme lead to a recommendation when asked to prepare Scheme. | [Clarify ambiguous references](../../reference/attedra_ref/agent_query.py#L277) before scoring or preparing a package. |
| [Comparison direction](test_review_coordination.py#L69) | Comparing B to A by identifier reverses the result obtained using the displayed names. | Carry the actual match offsets through [intent resolution](../../reference/attedra_ref/agent_query.py#L300). Test both directions for every accepted spelling. |
| [Finding-specific work](test_review_coordination.py#L94), AG10 | Inspecting the Door 102 finish finding returns duties for Door 105. | Filter [entry work](../../reference/attedra_ref/agent.py#L283) to the addressed family and supporting evidence. Retain the full list on the project work handle. |

### Earlier defects fixed in the corrected snapshots

The original 0.2.0 and dev1 both allow [a late citation in an Item definition to be ignored during deletion](test_review_base.py#L217) and [a property selector to obtain a whole-record plan](test_review_base.py#L244). Both also [spell a fractional delay](test_review_base.py#L88) as `PT2e-31S` in place of the required fixed decimal duration. All three checks pass on both corrected snapshots and dev2. Preserve them as regressions.

## Design assessment and release criteria

**Keep the separate clocks and evidence.** Frozen directive admission, a corrected historical view and actual issued capture answer different questions. The tests confirm that a late issue can fulfill the first shared demand while leaving the second outstanding. A consultant reissue does not capture the sheet's obligation. Availability of the directive and availability of the capture vary independently for four audiences. These distinctions should remain visible in the API.

**Resolve three design questions before expanding the profile.**

1. Section 13.3 requires eligible evidence at or after the directive. A connection duty is also met at the first instant at or after that directive when base reads the pair as requested. A late import may show the pair was already active then. Specify whether that produces drift alone or a capture at the directive boundary. Include the resulting issuer, record, period and outstanding count in a fixture. This question is excluded from the failure totals.
2. Define a single public identity for a generated duty across typed and wire calls. Specify where a client obtains the release selector and how old receipt projections map to it. Require a round trip including a renewed duty after a release.
3. Specify the atomic boundary for agent handoff, authorization revocation and approval consumption. Test grant changes before every external callback, during a queued write and after a committed receipt. A host should be able to answer a retry without reviving expired authority.

**Validate each layer separately.** A consistent database can preserve an incorrect decision. The two graph traversals share resolution, candidate selection and comparison. The SQL graph traversal uses SQLite over compiled relations. PostgreSQL handles durable storage. The [independent graph check](test_review_chains.py#L62) derives distances and proof arcs from raw directed edges with Floyd–Warshall. The tie test enumerates whole issues. The [two-project check](test_review_native.py#L264) builds expected periods from a boolean timeline over 16 cold commits, including three backfills and one correction. All three checks serve different purposes.

**Maintenance and recovery.** The unmodified dev2 [incremental experiment](../../scripts/measure_incremental.py) matched full replay on 28 pairs of committed histories and all 56 cold audits. With 1,000 unrelated observations, a local edit loaded 84 of 1,085 prior admissions and evaluated 2 ticks versus 22. A backfill in the long history evaluated 68 versus 70. These counts explain when replay cost remains high. Timings on this shared machine do not establish a performance guarantee. [Disconnecting the restore client](test_review_native.py#L201) after SQL insertion left all three tables empty. Retrying in the same destination preserved the digest, capture and history. This does not exercise server power loss.

**Release decision.** Require a clean run of the applicable checks for the intended profile, with any disputed draft outcomes resolved explicitly. Prioritize the five blockers above, wrong withdrawal targets, broken references, missing inventory, false alignment and preview identity before relying on recommendations or transferring live accounts. Recheck every prior snapshot with its matching reader. Preserve incompatible historical receipts for explicit reconciliation.

The [§10.5 baseline](../../Attedra_Specification.md#105-conformance) also requires a single implementation covering the common rules and §13. The base Session is triple-only. The native profile uses normalized ticks, host-resolved authority and identities, and period snapshots. Gaps include portable addressed begin/end/revise acts, full participant and interpretation histories, general corrections and policy coverage. For the 0.3 draft, durable chain detections, review continuity across material endpoint changes, successor links and full C01–C40 histories remain incomplete. The existing [option case map](../OPTIONS.md), [chain limits](../CHAINS.md), [native boundaries](../NATIVE.md) and [agent contract](../AGENT.md) describe the implemented subsets. There was no live provider, field study, external project data, or general proof over unbounded histories. These results do not establish full conformance or production readiness.

## Reproduction

Use Docker and uv from the checkout containing this suite. The first command runs only the independent tests in a disposable loopback PostgreSQL container. A failed review returns exit code 1. The command leaves the fixture results untouched.

```sh
bash scripts/run_conformance.sh --review -v
bash scripts/run_conformance.sh --review --json > /tmp/attedra-review.json
bash scripts/run_conformance.sh --review --source /path/to/trusted/Attedra-0.2.0
```

With Python 3.12, the offline subset needs no database or model. To run a single case use the second command below. To use a separately provisioned disposable database, set `ATTEDRA_DSN` and run the Python runner without `--offline` with psycopg 3.3.6 installed.

```sh
python3.12 -B conformance/review/run_review.py --offline
PYTHONPATH=reference:conformance/review:. python3.12 -B -m unittest \
  test_review_chains.WholeIssueOrders.test_C16_coincident_values_cannot_hide_a_feasible_winner
```

For each baseline, restore the trusted archive to a fresh directory and run its own `bash scripts/run_conformance.sh` there. The baseline command replaces that copy's generated results. Use `bash scripts/run_conformance.sh --measure-incremental` in dev2 to reproduce the paired experiment. All runs here used Python 3.12.13, psycopg 3.3.6 and PostgreSQL 18.6. No implementation, archive or original result file was changed.

The [matrix](matrix.json) records compressed archive digests, the package hashes verified by each fixture run, a separate review input digest, one status per method and paired history digests. The review digest covers the reference Python and SQL, package metadata and, on 0.3, the coordination example and test helpers. The suite digest covers the Python files here. Both hash the sorted relative name, a zero byte and the binary SHA-256 of the file. Baseline package hashes describe the archives before these review files and launcher changes.
