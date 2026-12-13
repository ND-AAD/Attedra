# Attedra 0.2.0 verification report

**13 December 2026 · Reference implementation and specification**

The [specification](Attedra_Specification.md) includes [§13 Design options](Design_Options.md). The PostgreSQL Session still accepts the base triple wire format. The adapter, quad storage checks and ordered design model are exercised separately. These results support the listed behaviors. Full 0.2.0 implementation conformance has not been established under §10.5.

## 1. Results

| Check | Outcome | Scope |
|---|---|---|
| [PostgreSQL fixtures](conformance/results.json) | 427 passed, 0 failures, 0 errors, 0 blocked | All 421 unchanged 0.1.0 cases and six new regressions in 18 families. |
| Transition check | Empty after each of the 427 fixtures | Base record perspective, §9.5.8 and I-17. No fixture opted out. |
| [Direct design model](conformance/test_design.py) | 38 tests passed | Ordered examples and adversarial histories, including nested capture, scoped projections, inherited conflict evidence, corrections to admission logic and removal followed by restoration. |
| [Wire adapter](conformance/test_adapter.py) | 10 tests passed | Includes a sweep across the explicit record inputs of all 427 fixtures and the §13.9 example. |
| [Harness and storage](conformance/test_runner.py) | 16 tests passed | Matching and hash stability, nested operations, isolated schemas, distinct lines sharing one triple and base null uniqueness. |

The 64 unit and integration tests run before the T fixtures. They are separate from the fixture totals in the JSON report. The [coverage guide](conformance/OPTIONS.md) explains which options were exercised and which operations are still missing. In particular, the base transition checks say nothing about the correctness of a persistent native option history.

Package SHA-256 is `3a6c8ea4b246393ddb72d416c40ecf5c92b498edb2ad92e9b45cd98f9f39a237`. The runner hashes path names and content of `.py`, `.sql`, `.json`, `.md`, `.toml` and `.sh` sources at the root and under `conformance/`, `examples/`, `reference/` and `scripts/`. It excludes this report, generated test and benchmark results and bytecode caches. This digest identifies tested inputs. A compressed archive has its own byte digest.

Run `bash scripts/run_conformance.sh` from the root. The unfiltered invocation uses a disposable database and a fresh random schema per fixture. Results from a filtered run are written separately. Use the matching-version schema for each reference interface.

### Review checks

The additional [base integrity cases](conformance/test_runner.py) cover references in Item definitions, scoped removal targets, stale confirmations, opaque evidence, competing writers, native coordinates in the base Session, exact numeric and temporal results, and preservation of earlier test output. [Direct option cases](conformance/test_design.py) include O14, O23, O46 and O54. The [change log](CHANGELOG.md) records the corrections. The fixture inputs are unchanged from the 0.2.0 candidate. Ordinary writes reject fixed snapshots before validation. Restoring one directive’s position preserves the evidence for another directive’s competing removal.

A separate review of the 0.2.0 source passed all 16 applicable methods. Five additional methods were skipped because they require later event sequencing, history or participant APIs. The suite SHA-256 is `3ee10896f2f9026ab6f06e9dc0741b47a02cec3944cce3a513ab6fd1705637e5`. These checks are separate from the 64 included tests.

The measurements below describe earlier builds. This review did not repeat the scale benchmarks. The base writer now serializes validation and maintenance within one schema, so earlier write timings do not establish current throughput.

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

**0.2.0 base checks.** The locality run grew unrelated data from 82 to 41,041 assertions. The `open_work` read loaded 63 records in 81 rows using 15 queries at each size. The `story` read loaded 84 records in 113 rows using 13 queries. A separate 60-subject smoke run checked the benchmark and normalization path. The original and copied project transition checks and the post-normalization check were empty. These two runs preceded a change to hash output exclusions and the corresponding harness test. They predate the reviewed writer and decision corrections. These observations are specific to this host and synthetic data.

**Historical measurements from 0.1.0.** The following results describe the earlier base implementation. They were recorded on 10 October 2026 for the release with package hash `6134730dffc62c66654c49ecd1d448f4afb0e1f3e92d052684e891a708c723ee`. Neither option performance nor a fresh 20,100-subject run is inferred from them.

**Scale** (`scripts/measure_scale.py`). A synthetic project of 20,100 subjects was written through the library's public API. It has doors, frames and hardware sets in 6,700 rooms on 67 floors, and holds:
- about 56,000 statements;
- 4,020 stories;
- 5,360 expectations.

An unrelated project of equal size was then copied into the same store, which made 175,788 assertions in all. Medians of 5 runs:

| Read (record perspective) | Before a normalization | After a project-wide normalization |
|---|---|---|
| `what_remains` | 2.0 s | 2.6–2.9 s |
| `open_stories` | 1.6 s | 2.1 s |
| `pending_review` | 1.6–1.7 s | 2.1 s |
| `open_work` | 1.6–1.7 s | 2.0–2.1 s |

Other results from the scale run:
- Each read gave the same answer, queries and rows before and after the unrelated project was added.
- The same reads computed by full derivation, instead of from the recorded beginnings and endings, gave identical answers and took 3–8 s.
- Writing the project-wide normalization took 5.8 s in one transaction. It ended the 335 conflict stories it resolved.
- The transition check over the project took 3.9 s, and it was empty.
- Statement writes took a median of 5.1 ms (p95 13 ms), and acts a median of 9.7 ms (p95 20 ms). Neither grew over the build.

These figures describe that host and that data only.

## 5. Not covered by measurement

The historical scale run did not exercise corrections, backfilled evidence, participant perspectives, the attention filter, expectations that name their own interpretation, or several normalizations at once. The conformance fixtures cover each of these for correctness.
