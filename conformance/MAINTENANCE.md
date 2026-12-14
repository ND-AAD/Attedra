# Persistent dependencies and incremental history

A link change on Door 107 should account for the detail it left, the detail it reached and the decisions that still depend on either. A new session can now reuse PostgreSQL work across commits. The three original tables remain the authority. Neither a cached result nor membership in a reverse index establishes a finding.

## Inspecting a change

On the [native example](NATIVE.md), use a fresh committed session.

```python
from attedra_ref.design import Quad
from examples.coordination import item

old = s.dependencies(item="detail-C")
s.state(Quad("door-107", "revision", "A-601", None),
        10, {"detail": item("detail-B")})
print(s.last_maintenance)
new = s.dependencies(item="detail-B")
rules_and_values = s.dependencies(property="acoustic_seal", at=10)
assert not any(s.audit().values())
```

`dependencies` returns admissions matching **any** supplied key in admission order. Item searches include subjects and mentions. Property searches include both sides of a carry rule and its link property. `option=` seeks line mentions. `reference=Quad(...)` seeks direct references to the exact quad, including controls. The query returns historical candidates, including displaced evidence. Each row reports the original event tick `at` and a conservative `earliest` tick, which includes earlier corrected dates for that state and its corrections. The optional cutoff filters the latter. A later correction can therefore appear at an earlier cutoff. Use a resolved frame to establish current validity. An index lookup cannot answer who had seen a document. Only use it in a trusted account context.

## Write path

1. The writer takes the same table lock as the full writer. Reverse keys are stored on each admission in a GIN-indexed array. Partial indexes cover the non-isolated admissions and missing metadata. The effective-date index checks the upper bound on stored event dates. A change to a payload or receipt invalidates its keys.
2. A single ordinary base statement strictly newer than all prior events may use a sparse read. Retain controls, rules, links, previously mentioned or repeated subjects, all admissions on the written subject and all newly referenced Items. Omit only older isolated base facts whose absence cannot affect this edit. Recover an old isolated fact when the first reference to it arrives. Reclassify it within the same transaction. Batches, unproven shapes, options, ties, withdrawals, corrections and backfills load the entire account.
3. Build conservative project reachability from the loaded historical mentions in both directions. This includes obsolete paths. A new detached singleton can skip both period sweeps. A disconnected edit can skip carried work under the narrower control and link tests. Direct comparison generally spans the account. This is a first pruning strategy. Real connected components can still be large.
4. Compute the earliest possible effect of the batch. A correction includes the original, every previous effective date and the replacement. Resume direct and chain histories independently at the latest retained boundary **strictly before** that effect. Re-evaluate each affected tick as a unit. Preserve closed episodes, prior addresses and exact proof changes. A single ordinary backfill may reuse the later tail only when every inserted property is superseded, the entire period state matches at a retained boundary and the restricted history has no intervening ordering or decision semantics. Otherwise continue to the end.
5. Save at most eight cuts per project per engine, favoring recent dates and retaining samples farther back. Identical states within a project share a payload. A version, project, admission head and digest guard each cache. The bound is on the number of cuts. Long histories can make even one cut large. Write an authoritative period revision only when the result changed. Commit admissions, keys, caches and revisions together.

`last_maintenance` counts admissions loaded before this batch and ticks across both engines and all projects. A tick can involve many designs and comparisons. Counters describe work completed by the session. A caller can still roll back an outer transaction. `NativeSession(conn, incremental=False)` uses a complete admission and period sweep while maintaining the same derivative data for the next writer.

## Current work in a new session

Each writer also builds one latest set of public direct work frames per project. This costs an extra frame evaluation and space proportional to that work. The sweep counter excludes this step. A cold `work(at, mode, project, option=None)` at or after that boundary reads the project cache with the current admission head and dependency invalidation guard in one statement. A tie about a review at the boundary applies only there. The cache is disposable and grants no authorization.

Inside a batch, with `incremental=False`, at an earlier cutoff or without a valid matching frame the reader replays the account. The [cold-read tests](test_current_work.py) prohibit loading admissions on the fast path, compare with full reconstruction and check fallback. Project scope can include shared base facts. This optimization does not bound the size of a project or accelerate every lookup.

## Verification, failure and rollback

A sparse load checks included receipts and anchors at the current head. Only full replay verifies every intervening hash. A missing index entry or detected invalid cache disables reuse. A missing project cache requires that project's sweep. The audit independently reloads every admission, regenerates reverse keys, checks available cache heads and compares the latest histories with full reconstruction using SQL traversal for chains. The engines share interpretation and resolution logic. The digest is an integrity check, with no authentication or defense against a privileged writer. Restrict direct SQL changes to a controlled recovery procedure.

Attedra 0.3.4.dev1 uses checkpoint version 7. Earlier checkpoints can omit a hand-over, a prior pair-state capture or a derived review boundary. The writer discards even correctly checksummed older checkpoints and performs a full evaluation. The [upgrade regression](test_indexing.py) exercises this path.

Keep the original database, application ledger, matching reader and verified archive. On a separate copy of a 0.3.0, 0.3.1, 0.3.2 or 0.3.3 database, run `NativeSession(conn).rebuild_indexes()` and verify that `audit()` returns no differences or unverified entries. Compare exact duty selectors and the ownership and dates of open periods at the same cutoffs. A conflicting recorded history or a [wire rule with no evidence of format selection](NATIVE.md#rule-admission-and-replay) can prevent verification. Reconcile it against the original evidence before switching readers. Run the host ledger installation separately as described in the [agent guide](AGENT.md).

Fresh native schemas include [maintenance.sql](../reference/maintenance.sql). For an independent 0.3.0.dev1 copy that lacks the acceleration columns, install the following in a transaction before using this reader.

```python
from pathlib import Path
from attedra_ref.native import NativeSession

with conn.transaction():
    conn.execute(Path("reference/maintenance.sql").read_text())
    NativeSession(conn).rebuild_indexes()
```

Reindexing checks authority and regenerates disposable data. It leaves the archive digest and issued history intact. A prior inconsistent account, including an old revision that disagrees with corrected provenance, can fail verification. Preserve the failed copy for investigation. Never bless a mismatch by rewriting a receipt. Roll back by reopening the untouched original with its matching reader, retaining any later admissions for reconciliation. Archives exclude keys and checkpoints. A failed restore leaves an empty destination. See [recovery](NATIVE.md#migration-and-rollback).

## Evidence and remaining cost

Run `bash scripts/run_conformance.sh --measure-incremental` to compare pairs of fresh schemas. Add `--quick` for two short histories or `--repeat 3` for repeated observations. Each pair receives identical commands. A different history digest or a failed cold audit stops the run. The default experiment adds 0, 100 and 1,000 unrelated one-time observations, then separately extends the connected case to 32 initial dates.

During development, one 1,000-row trial produced the following work counts. These are workload observations. Database cache state and unrelated host activity affect timing.

| Edit | Prior records loaded / available | Incremental ticks | Full ticks |
|---|---:|---:|---:|
| Detached new observation | 84 / 1,084 | 0 | 20 |
| Local link | 84 / 1,085 | 2 | 22 |
| Shared detail | 85 / 1,086 | 2 | 24 |
| Insert at tick 4 | 1,087 / 1,087 | 18 | 24 |
| Move to tick 7 | 1,088 / 1,088 | 19 | 25 |
| Withdraw shared revision | 1,089 / 1,089 | 2 | 27 |

In the 32-date case a local link required 2 of 68 ticks. The early insertion required 68 of 70 and could cost more than replay. Replaying selected admissions can itself rescan prior events. Reading and serializing long period states, rebuilding reachability, comparing every affected pair and serializing writers still cost time. No constant-time bound follows. Next measure narrowly scoped replay of connected histories, compressed checkpoint deltas and a cost-based switch to a full sweep.

Regression suites cover [cold reopen, indexing and atomicity](test_indexing.py), [transaction-by-transaction replay](test_maintenance_invariants.py), [direct periods](test_direct_incremental.py) and [carried periods](test_chain_incremental.py). See [scaling](../SCALING.md) for the broader complexity analysis.
