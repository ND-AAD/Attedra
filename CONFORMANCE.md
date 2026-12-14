# Attedra 0.3.4.dev1 verification report

**14 December 2026 · Reference implementation against the 0.2.0 specification**

The [0.3.0 specification draft](specification/0.3.0-draft/README.md) has its own [comparison with this reader](specification/0.3.0-draft/Comparison.md). All eleven selected observations now match. The draft probes are outside the totals below.

**Reference implementation for supervised evaluation.** This development build addresses late connection evidence, hand-over, chain admission, review and unit evidence. Check the ordering, ownership and exact selectors of existing work on a separate database copy before switching readers. The common model and schemas remain at 0.2.0.

**Both chain evaluators give the correct outcome and citations for 164 tested issue schedules.** All 32 independent methods that failed on dev2 continue to pass. The independent suite ran the same 69 methods against 0.3.4.dev1, with no skips or errors. The [original review and its release concerns](conformance/review/README.md) describe the earlier builds. The [original matrix](conformance/review/matrix.json) remains unchanged.

## 1. Results

| Test group | Dev2 | Dev3 | 0.3.1 | 0.3.2 | 0.3.3 | 0.3.4.dev1 | Evidence |
|---|---:|---:|---:|---:|---:|---:|---|
| Unit and integration tests | 228 | 250 | 280 | 320 | 355 | 396 | All passed in each build |
| Independent review | 37/69 | 69/69 | 69/69 | 69/69 | 69/69 | 69/69 | [Status of each method](conformance/review.results.json) |
| PostgreSQL base fixtures | 427/427 | 427/427 | 427/427 | 427/427 | 427/427 | 427/427 | [All 18 families](conformance/results.json) |
| Compatibility copies and restores | 427 | 427 | 427 | 427 | 427 | 427 | Compared transition audits at the original cutoff |
| Additional ordering study per evaluator | Unmeasured | 82/164 | 164/164 | 164/164 | 164/164 | 164/164 | [Enumeration and expected evidence](conformance/test_issue_order.py) |

The additional study checked 920 feasible orderings across 164 small schedules. On dev3, each evaluator gave 36 incorrect outcomes and cited an unattainable or incomplete set of supporting records in another 46 schedules. In this study, both chain evaluators carry an explicit order across subjects in the same communication. A withdrawal of one tied statement no longer removes a different candidate or makes its evidence interchangeable. Both methods matched the independent enumeration in every case. This is a bounded check. The chain enumeration and the new check of direct reads and joint outcomes each count as one project test.

Each fixture ran once against a new schema and included the transition check. All 427 inputs are byte-identical to dev2. No fixture was skipped, blocked or failed. A comparison of audits preserves any unverified entries in the original result. It cannot independently validate the interpretation of those entries.

The 0.2.0 release also passed all 16 applicable independent checks. Five checks requiring later APIs were skipped for that version. This corrects both outstanding failures in the archived 0.2.0 review build. To repeat the comparison, run `bash scripts/run_conformance.sh --review --source /path/to/0.2.0` from a 0.3.0 checkout.

### 0.3.4.dev1 regression coverage

The 41 added methods cover [pair-state capture and option hand-over](conformance/test_option_gaps.py), [origin format and replay](conformance/test_chain_formats.py), [reviewed chain evidence](conformance/test_chain_review.py) and [duration interpretation](conformance/test_chain_units.py). A new agent can retrieve the applicable review and its proof. A changed endpoint leaves the successor unreviewed. The [draft comparison](specification/0.3.0-draft/Comparison.md) links the earlier and current results for the same eleven observations.

### 0.3.3 regression coverage

The 35 added methods include the following checks. The independent suite and base fixtures are unchanged.

| Checks | What a new reader must recover |
|---|---|
| [10 frame and identity tests](conformance/test_frame_fidelity.py) | Typed participant and milestone lookups, scoped listings, uncertain delivery and exact dependencies |
| [11 history tests](conformance/test_history_fidelity.py) | The review that covered the original disagreement, all feasible ending dates, one owner under two supports and the link after cancellation |
| [11 interchange tests](conformance/test_wire_fidelity.py) | Issuer and order, original receipts, admission versus review frame, and atomic rejection of invalid controls and unsafe projections |
| [3 current work tests](conformance/test_current_work.py) | Results identical to full replay with admission loading disabled on eligible cold reads, plus fallback, backfill, rollback and rebuild |

The fast path covers current direct work. It still checks the account head and dependency metadata. The [exchange table](conformance/NATIVE.md#exchange-coverage) lists operations that require a full receipt or host inputs.

### 0.3.2 reliability and query coverage

The 40 new project tests exercise the fixes below on synthetic records. The earlier 0.3.1 checks remain in the suite.

| Finding | Status in this build | Regression coverage |
|---|---|---|
| R09 · Inconsistent issue order | Fixed across subjects and options. Both individual fields and joint positions agree with the 164 enumerated schedules. A withdrawal applies only to its target. Contradictory issue order fails before admission. | [Whole issues](conformance/test_whole_issue.py) |
| R10 · Duplicate conflict ownership | Fixed for adoption, sub-option inheritance and capture. A handover links the matching earlier period. A reissue with the same value retains its own evidence. | [History and restore](conformance/test_chain_handover.py) |
| R11 · Changing expectation identifiers | Tested both admission orders, property-specific reuse, independent project supports and corrected effective dates. Earlier selectors survive release, restart and archive restore. | [Shared expectations](conformance/test_duty_identity.py) |
| R12 · Named preview failures | Fixed for chain reports, comparisons and earlier answers. The reader checks registration at the requested cutoff and retains its identity. | [Preview frames](conformance/test_preview_frames.py) |
| R13 · Partial question answered as complete | Fixed for the tested property lists, aliases, subjects and frames. North Quay returns nine pairs and both disagreements. A missing comparison leaves agreement unverified. | [Question scope](conformance/test_question_scope.py) |
| Stale history checkpoint | Fixed by rejecting cached histories from version 4 and earlier, even with a valid checksum. | [Checkpoint fallback](conformance/test_indexing.py) |

The North Quay report now distinguishes a question about a single recorded value from a question about conflict. A finish lookup at Door 101 can return paint. The same evidence supplies zero pairs for a finish comparison. The planner shows the filters, exclusions, absent positions, gaps and unresolved results so a reviewer can check that distinction.

### Reliability checks carried forward from 0.3.1

The 0.3.1 patch added 25 methods, including the [authorization deadline check](conformance/test_agent.py). Each of the six priority fixes includes a check on a reopened database.

| Area | What the tests verify |
|---|---|
| [Qualification and removal](conformance/test_qualification_changes.py) | The work list, direct standing and transition audit agree after a withdrawal, correction or reversal. A wrong-value submission can still depend on its eligibility rule. Removal checks cover historical participant views and identify the affected duty. |
| [Tied corrections](conformance/test_correction_ties.py) | Reversing the IDs or import order leaves disputed fulfillment ambiguous. Properties shared by every alternative remain definite. A 14-level correction chain propagates the final value. |
| [Connections](conformance/test_lifecycle_order.py) | A reconnect that follows a disconnect at the same instant restores the path. An unresolved order leaves possible work visible. An independent active path makes membership definite. |
| [Directive admission](conformance/test_native_fixes.py) | A binding to a different option or superseded context fails without occupying the decision address. A current proposal can still have zero duties. |
| [Base references and order](conformance/test_runner.py) | An ambiguous receipt cannot select another source. An explicit sequence can cross an intervening sparse row. Disjoint dates take precedence over contradictory order evidence. |

### Independent findings by area

| Area | Dev2 passed | 0.3.2 passed | Correction |
|---|---:|---:|---|
| [Base Session](conformance/review/test_review_base.py) | 8/9 | 9/9 | Reject fixed snapshots before validating a write. A caller can no longer duplicate a milestone ordinal using an older snapshot. |
| [Decisions](conformance/review/test_review_decisions.py) | 7/12 | 12/12 | Respect explicit order at one tick, apply each directive’s restoration separately and transfer only the matching conflict. Preserve the withdrawal that actually ended the work. |
| [Chains](conformance/review/test_review_chains.py) | 8/15 | 15/15 | Keep feasible whole issues, scope uncertainty to dependent places and distinguish a passing comparison from loss of a rule, route or endpoint. |
| [Native records](conformance/review/test_review_native.py) | 4/17 | 17/17 | Validate references, replacements, pair lifecycle and archive inventory. Preserve selection identity, exact duty targets and formats. Consume removal plans once. Reopen ambiguous histories without a false ending. |
| [Coordination](conformance/review/test_review_coordination.py) | 10/16 | 16/16 | Separate previews, resolve labels in question order, scope finding work, check access before model delivery and bind approval to the original task and store. |

The counts describe test methods. More than one can expose the same defect. The three-issue comparison is one example. One feasible last issue still disagrees, while two agree. The corrected evaluators report ambiguity and leave the period open after a restart and restore.

### Earlier project checks and index coverage

- [Design options](conformance/OPTIONS.md) cover 41 design tests, 42 history tests and [seven additional ordering and transfer checks](conformance/test_decision_fixes.py). The native suite also runs all 83 design and history checks in database sessions. They count only once as distinct cases.
- [Native PostgreSQL](conformance/NATIVE.md) covers 20 existing tests and [five additional admission, removal, identity and recovery checks](conformance/test_native_fixes.py).
- [Chained comparisons](conformance/CHAINS.md) cover 30 graph tests, six history tests and [seven regression tests](conformance/test_chain_fixes.py) plus the enumeration above. When constructing a chain engine from a raw snapshot, supply the [order and withdrawal metadata](conformance/CHAINS.md).
- [Persistent history](conformance/MAINTENANCE.md) covers ten index, seven database differential, six direct and eleven chain tests.
- [Coordination](conformance/AGENT.md) covers 28 offline tests, [three delivery and question checks](conformance/test_coordination_fixes.py) and [seven PostgreSQL approval tests](conformance/test_agent_native.py). All provider calls were scripted.
- The [wire adapter](conformance/test_adapter.py) and [runner](conformance/test_runner.py) cover ten conversion and 21 harness or integrity checks.

### What to do with an earlier account

Keep the original reader and database together. For the base Session, check Item IDs against the [compact reference rules](conformance/README.md#4-references-in-results-and-steps) before switching. On a separate copy, run `transition_check` and compare stored Connection properties with the `derived` result of `exact`. Reconcile stale endings or lifecycle state against the original evidence. Installing the patch does not rewrite existing data.

For native accounts, an earlier directive based on a mismatched issuer binding may fail admission replay. Keep its original receipt for review. Restore a trusted copy into an empty 0.3.4.dev1 schema and compare the full audit, exact history, outstanding duties and issuers at the same cutoff. On a separate physical copy of a 0.3.0, 0.3.1, 0.3.2 or 0.3.3 database, [rebuild the version 7 checkpoints and audit the copy](conformance/MAINTENANCE.md#verification-failure-and-rollback) before use. Rebuilding a cache cannot repair contradictory evidence in the original history. For an existing proposal ledger, run the separate [host installation](conformance/AGENT.md). An earlier pending approval without a task binding requires a fresh review and request key. Previously issued receipts remain available under host authorization.

Four 0.3.3 archives were tried in separate empty schemas. An ordinary wire account and a typed rule account restored, exported with identical digests and passed audit after a fresh write. North Quay preserved its archive digest, recorded history and open duty counts of two, one and zero. A wire rule that the old reader promoted without explicit format selection failed with `admission_unverified` and left the destination empty. Preserve its original reader and evidence. See [rule admission and replay](conformance/NATIVE.md#rule-admission-and-replay).

Three synthetic 0.3.2 archives were rehearsed on separate empty schemas. North Quay retained its digest, recorded history and two, one and zero outstanding duties at ticks 6, 7 and 8. A second account retained the original issuer assignment and issue order through its receipts, exported with the same digest and passed audit after a 0.3.3 write. The third account recorded an oak versus steel review as still current after oak changed to pine. Restore returned `admission_unverified` and left the destination empty. Preserve that account with its original reader for reconciliation. There is no automatic rewrite of its issued history.

Two synthetic archives created with 0.3.1 restored into separate empty schemas under 0.3.2. Both exported again with their original digests. Rebuilding the North Quay indexes and reopening the database preserved the recorded history and two, one and zero outstanding duties at ticks 6, 7 and 8. A mixed typed and wire account retained the original expectation selector and accepted a release through the earlier generated alias. Both audits were clean. These examples cover two specific histories.

In the earlier North Quay rehearsal, dev4 restored the dev2 archive with identical history and two, one and zero open duties at ticks 6, 7 and 8. A subsequent write passed audit. A different dev2 archive had already recorded an incorrect ending for the unordered comparison. Dev4 rejected it and left the destination empty. Replaying the underlying example kept the period open. Reconcile inconsistent records with the original evidence before switching readers.

### Reproduction and limits

Run `bash scripts/run_conformance.sh` for all three suites. Use `bash scripts/run_conformance.sh --review -v` for just the independent methods. Full runs write separate reports. A fixture filter leaves the full reports intact.

Tested package SHA-256 is `acf2e02677164903194de1375b16e959982e4ead14819f2f43f4abbcc7fc6c40`. The [runner](conformance/run.py) hashes relative paths and contents of source, fixture and documentation files at the root and under conformance, examples, reference and scripts. It omits this report, generated outputs and bytecode caches. The [independent runner](conformance/review/run_review.py) uses its own narrower source fingerprint. The unchanged independent suite SHA-256 is `3ee10896f2f9026ab6f06e9dc0741b47a02cec3944cce3a513ab6fd1705637e5`.

The [common rules](Attedra_Specification.md) and [design options](Design_Options.md) remain at 0.2.0. These checks do not establish full §10.5 conformance, live provider behavior or production readiness. The native profile still relies on host-resolved identities, effective ticks and authority. Coverage of participant histories, interpretation, mixed endings and portable period acts remains partial. Both chain evaluators share resolution and comparison code. The question of a connection already active at the decision boundary after a late import remains outside the independent pass count.

### Known limitations

The ordering study covers small, finite schedules. It cannot establish correctness for all combinations of scope changes, late deliveries, corrections and decisions. Test the cutoffs and exact receipts relevant to each account.

The offline planner uses the authorized vocabulary and a limited set of question forms. Verify the displayed subjects, properties, perspective and comparison counts for unfamiliar wording. Multiple subjects or conflicting design frames can require a narrower question. Field use with live client records remains untested.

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
