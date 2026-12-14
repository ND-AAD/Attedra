# Attedra 0.3.1 verification report

**14 December 2026 · Reference implementation against the 0.2.0 specification**

**Use this patch for supervised evaluation.** A corrected issuer or withdrawn eligibility rule can reopen a duty. Tied corrections and uncertain scope can move work into `ambiguous`. Inspect those entries and `ambiguous_scope` alongside the open count. This release keeps the 0.2.0 model and schemas.

The coordination agent now checks the task deadline after a successful authorization callback. A [regression test](conformance/test_agent.py) advances the clock to the deadline while authorization is pending. The provider receives no menu.

**Both chain evaluators give the correct outcome and citations for 164 tested issue schedules.** All 32 independent methods that failed on dev2 continue to pass. The independent suite ran the same 69 methods against 0.3.1, with no skips or errors. The [original review and its release concerns](conformance/review/README.md) describe the earlier builds. The [original matrix](conformance/review/matrix.json) remains unchanged.

## 1. Results

| Test group | Dev2 | Dev3 | 0.3.1 | Evidence |
|---|---:|---:|---:|---|
| Unit and integration tests | 228 | 250 | 280 | All passed in each build |
| Independent review | 37/69 | 69/69 | 69/69 | [Status of each method](conformance/review.results.json) |
| PostgreSQL base fixtures | 427/427 | 427/427 | 427/427 | [All 18 families](conformance/results.json) |
| Compatibility copies and restores | 427 | 427 | 427 | Compared transition audits at the original cutoff |
| Additional ordering study per evaluator | Unmeasured | 82/164 | 164/164 | [Enumeration and expected evidence](conformance/test_issue_order.py) |

The additional study checked 920 feasible orderings across 164 small schedules. On dev3, each evaluator gave 36 incorrect outcomes and cited an unattainable or incomplete set of supporting records in another 46 schedules. In this study, both chain evaluators carry an explicit order across subjects in the same communication. A withdrawal of one tied statement no longer removes a different candidate or makes its evidence interchangeable. Both methods matched the independent enumeration in every case. This is a bounded check. The enumeration counts as one of the 280 project tests.

Each fixture ran once against a new schema and included the transition check. All 427 inputs are byte-identical to dev2. No fixture was skipped, blocked or failed. A comparison of audits preserves any unverified entries in the original result. It cannot independently validate the interpretation of those entries.

The 0.2.0 release also passed all 16 applicable independent checks. Five checks requiring later APIs were skipped for that version. This corrects both outstanding failures in the archived 0.2.0 review build. To repeat the comparison, run `bash scripts/run_conformance.sh --review --source /path/to/0.2.0` from a 0.3.0 checkout.

### Reliability checks in this patch

The 280 project tests include 25 new methods since 0.3.0, including the deadline test. They use synthetic records. Each of the six priority fixes includes a check on a reopened database.

| Area | What the tests verify |
|---|---|
| [Qualification and removal](conformance/test_qualification_changes.py) | The work list, direct standing and transition audit agree after a withdrawal, correction or reversal. A wrong-value submission can still depend on its eligibility rule. Removal checks cover historical participant views and identify the affected duty. |
| [Tied corrections](conformance/test_correction_ties.py) | Reversing the IDs or import order leaves disputed fulfillment ambiguous. Properties shared by every alternative remain definite. A 14-level correction chain propagates the final value. |
| [Connections](conformance/test_lifecycle_order.py) | A reconnect that follows a disconnect at the same instant restores the path. An unresolved order leaves possible work visible. An independent active path makes membership definite. |
| [Directive admission](conformance/test_native_fixes.py) | A binding to a different option or superseded context fails without occupying the decision address. A current proposal can still have zero duties. |
| [Base references and order](conformance/test_runner.py) | An ambiguous receipt cannot select another source. An explicit sequence can cross an intervening sparse row. Disjoint dates take precedence over contradictory order evidence. |

### Independent findings by area

| Area | Dev2 passed | 0.3.1 passed | Correction |
|---|---:|---:|---|
| [Base Session](conformance/review/test_review_base.py) | 8/9 | 9/9 | Reject fixed snapshots before validating a write. A caller can no longer duplicate a milestone ordinal using an older snapshot. |
| [Decisions](conformance/review/test_review_decisions.py) | 7/12 | 12/12 | Respect explicit order at one tick, apply each directive’s restoration separately and transfer only the matching conflict. Preserve the withdrawal that actually ended the work. |
| [Chains](conformance/review/test_review_chains.py) | 8/15 | 15/15 | Keep feasible whole issues, scope uncertainty to dependent places and distinguish a passing comparison from loss of a rule, route or endpoint. |
| [Native records](conformance/review/test_review_native.py) | 4/17 | 17/17 | Validate references, replacements, pair lifecycle and archive inventory. Preserve selection identity, exact duty targets and formats. Consume removal plans once. Reopen ambiguous histories without a false ending. |
| [Coordination](conformance/review/test_review_coordination.py) | 10/16 | 16/16 | Separate previews, resolve labels in question order, scope finding work, check access before model delivery and bind approval to the original task and store. |

The counts describe test methods. More than one can expose the same defect. The three-issue comparison is one example. One feasible last issue still disagrees, while two agree. The corrected evaluators report ambiguity and leave the period open after a restart and restore.

### Project checks

- [Design options](conformance/OPTIONS.md) cover 41 design tests, 42 history tests and [seven additional ordering and transfer checks](conformance/test_decision_fixes.py). The native suite also runs all 83 design and history checks in database sessions. They count only once as distinct cases.
- [Native PostgreSQL](conformance/NATIVE.md) covers 20 existing tests and [five additional admission, removal, identity and recovery checks](conformance/test_native_fixes.py).
- [Chained comparisons](conformance/CHAINS.md) cover 30 graph tests, six history tests and [seven regression tests](conformance/test_chain_fixes.py) plus the enumeration above. When constructing a chain engine from a raw snapshot, supply the [order and withdrawal metadata](conformance/CHAINS.md).
- [Persistent history](conformance/MAINTENANCE.md) covers nine index, seven database differential, six direct and eleven chain tests.
- [Coordination](conformance/AGENT.md) covers 28 offline tests, [three delivery and question checks](conformance/test_coordination_fixes.py) and [seven PostgreSQL approval tests](conformance/test_agent_native.py). All provider calls were scripted.
- The [wire adapter](conformance/test_adapter.py) and [runner](conformance/test_runner.py) cover ten conversion and 21 harness or integrity checks.

### What to do with an earlier account

Keep the original reader and database together. For the base Session, check Item IDs against the [compact reference rules](conformance/README.md#4-references-in-results-and-steps) before switching. On a separate copy, run `transition_check` and compare stored Connection properties with the `derived` result of `exact`. Reconcile stale endings or lifecycle state against the original evidence. Installing the patch does not rewrite existing data.

For native accounts, an earlier directive based on a mismatched issuer binding may fail admission replay. Keep its original receipt for review. Restore a trusted copy into an empty 0.3.1 schema and compare the full audit, exact history, outstanding duties and issuers at the same cutoff. On a physical dev2 or dev3 copy, [rebuild the version 4 checkpoints and audit the copy](conformance/MAINTENANCE.md#verification-failure-and-rollback) before use. For an existing proposal ledger, run the separate [host installation](conformance/AGENT.md). An earlier pending approval without a task binding requires a fresh review and request key. Previously issued receipts remain available under host authorization.

In the earlier North Quay rehearsal, dev4 restored the dev2 archive with identical history and two, one and zero open duties at ticks 6, 7 and 8. A subsequent write passed audit. A different dev2 archive had already recorded an incorrect ending for the unordered comparison. Dev4 rejected it and left the destination empty. Replaying the underlying example kept the period open. Reconcile inconsistent records with the original evidence before switching readers.

### Reproduction and limits

Run `bash scripts/run_conformance.sh` for all three suites. Use `bash scripts/run_conformance.sh --review -v` for just the independent methods. Full runs write separate reports. A fixture filter leaves the full reports intact.

Tested package SHA-256 is `94035b18a2e75bf3b15dd057f58ed66af25853b59e6c4285e983c00fc579f645`. The [runner](conformance/run.py) hashes relative paths and contents of source, fixture and documentation files at the root and under conformance, examples, reference and scripts. It omits this report, generated outputs and bytecode caches. The [independent runner](conformance/review/run_review.py) uses its own narrower source fingerprint. The unchanged independent suite SHA-256 is `3ee10896f2f9026ab6f06e9dc0741b47a02cec3944cce3a513ab6fd1705637e5`.

The [common rules](Attedra_Specification.md) and [design options](Design_Options.md) remain at 0.2.0. These checks do not establish full §10.5 conformance, live provider behavior or production readiness. The native profile still relies on host-resolved identities, effective ticks and authority. Coverage of participant histories, interpretation, mixed endings and portable period acts remains partial. Both chain evaluators share resolution and comparison code. The question of a connection already active at the decision boundary after a late import remains outside the independent pass count.

### Known limitations

Additional targeted examples reproduce five limitations also present in 0.3.0. They are outside the pass counts above.

- Direct design reads and chained comparisons can disagree on the order of a communication covering several subjects or options.
- After adoption or selection of a sub-option, the same conflict can appear under two owners. Verify the underlying carriers before assigning work.
- A typed directive sharing a wire expectation can change its resolved identifier on historical reads. Compare with the original stored selector before linking records across APIs.
- A registered preview can fail during chain reporting or historical answer lookup. Use verified explicit members for those reads.
- The offline planner can omit one of several properties or an unknown door. Ask about one known subject and property at a time and verify scope against the evidence.

Many simultaneous, relevant correction ties can increase evaluation time. The nested-correction checks cover acyclic records. There is no dedicated diagnostic for cyclic corrections.

## 2. Environment

| | |
|---|---|
| Database | PostgreSQL 18.6, image `postgres@sha256:74935e72241653ca55e0414067e6d8763aceb8a810eb51b452253ec3dcfc4336` (postgres:18), started fresh by the script |
| Python | 3.12.13, provided by uv (`uv run --no-project --python 3.12`) |
| Driver | psycopg 3.3.6 (`psycopg[binary]==3.3.6`); the library uses nothing else outside the Python standard library |
| Host | macOS 26.6.2 on arm64 (Apple A18 Pro, 8 GB); Docker Desktop 29.6.1 (linux/arm64 VM, 6 CPUs, about 3.8 GiB) |

The base store uses the three tables of `reference/schema.sql` (items, connections, assertions), with indexes and four IMMUTABLE helper functions for discovery. It has no other tables, views, triggers or sequences.

## 3. By family

| Family | Subject | Fixtures |
|---|---|---|
| T01 | Primitive integrity and references | 49 |
| T02 | Sparse carry-forward | 13 |
| T03 | Structured replacement | 8 |
| T04 | Value comparison | 13 |
| T05 | Current-value withdrawal | 14 |
| T06 | Partial and bulk withdrawal | 19 |
| T07 | Expectation identity and support | 19 |
| T08 | Source qualification | 18 |
| T09 | Fulfillment | 32 |
| T10 | Time and distribution | 28 |
| T11 | Comparison paths | 18 |
| T12 | Review and attention | 18 |
| T13 | Story chronology | 42 |
| T14 | Recorded basis | 7 |
| T15 | Error operations | 28 |
| T16 | Structural history and scope | 18 |
| T17 | Portability and extension handling | 12 |
| T18 | Recorded beginnings and endings, ending policies and normalization | 71 |

Every fixture lists the rule identifiers it exercises. `examples/README.md` maps the worked examples of §12 to their fixtures.

## 4. Measurements and their limits

**Earlier dev4 replay check.** On synthetic North Quay data, the incremental and full evaluators produced identical recorded histories after all 28 paired writes across four workloads. All 56 audits after reopening the stores were clean. The runs used a shared host and one timing sample per mode and operation. They establish repeatable outcomes for these inputs, without establishing a performance guarantee.

**Earlier 0.3.0.dev2 checks.** The [incremental benchmark](conformance/MAINTENANCE.md) compared 28 pairs of committed histories across four workloads. The typed digests agreed and all 56 cold audits were clean. With 1,000 unrelated observations one local link edit loaded 84 of 1,085 prior admissions and evaluated two history steps instead of 22. On the 32-date account a backfill needed 68 of 70 steps. There was one timing sample per mode and operation on a shared host. Wall-clock gains vary and some backfills were slower. The replay mode rebuilds all periods, including the same derivative indexes. Both modes share admission and resolution code.

**Earlier 0.3.0.dev1 checks.** The [scaling guide](SCALING.md) distinguishes the work to accept a new snapshot, propagate changed facts, compare evidence and deliver findings. A 400-receiver example revisited one place after a local edit and all 400 after a shared edit. A separate fan-out test of 4,000 receivers made one common comparison and returned 4,000 findings. Recomputing a native snapshot or an audit still loads the account, including unrelated records. The [chain guide](conformance/CHAINS.md) gives additional sizes and the proof comparison checks.

**Earlier 0.2.0 base checks.** The locality run grew unrelated data from 82 to 41,041 assertions. The `open_work` read loaded 63 records in 81 rows using 15 queries at each size. The `story` read loaded 84 records in 113 rows using 13 queries. A separate 60-subject smoke run checked the benchmark and normalization path. The original and copied project transition checks and the post-normalization check were empty. These two runs preceded a change to hash output exclusions and the corresponding harness test. They used the base implementation from the 0.2.0 package. These observations are specific to this host and synthetic data.

**Historical measurements from 0.1.0.** The following results describe the earlier base implementation. They were recorded on 10 October 2026 for the release with package hash `6134730dffc62c66654c49ecd1d448f4afb0e1f3e92d052684e891a708c723ee`. Neither option performance nor a fresh 20,100-subject run is inferred from them.

**Scale** (`scripts/measure_scale.py`). A synthetic project of 20,100 subjects used the library's public API. It had doors, frames and hardware sets in 6,700 rooms on 67 floors, about 56,000 statements, 4,020 stories and 5,360 expectations.

An unrelated project of equal size was then copied into the same store, which made 175,788 assertions in all. The table reports medians of five runs.

| Read (record perspective) | Before a normalization | After a project-wide normalization |
|---|---|---|
| `what_remains` | 2.0 s | 2.6–2.9 s |
| `open_stories` | 1.6 s | 2.1 s |
| `pending_review` | 1.6–1.7 s | 2.1 s |
| `open_work` | 1.6–1.7 s | 2.0–2.1 s |

Other measurements covered locality, transition checks and writes.
- Each read gave the same answer, queries and rows before and after the unrelated project was added.
- The same reads computed by full derivation, instead of from the recorded beginnings and endings, gave identical answers and took 3–8 s.
- Writing the project-wide normalization took 5.8 s in one transaction. It ended the 335 conflict stories it resolved.
- The transition check over the project took 3.9 s, and it was empty.
- Statement writes took a median of 5.1 ms (p95 13 ms), and acts a median of 9.7 ms (p95 20 ms). Neither grew over the build.

These figures describe that host and that data only.

## 5. Not covered by measurement

The historical scale run did not exercise corrections, backfilled evidence, participant perspectives, the attention filter, expectations that name their own interpretation, or several normalizations at once. The conformance fixtures cover each of these for correctness.
