# Native PostgreSQL profile

This is the native reference implementation behind [the option cases](OPTIONS.md). Keep a separate, empty schema for each independent project account. A source library, the projects that read it and the directives they share belong in the same account if they are to be checked together. The application owns identity, issuance, distribution and authority. A project label alone is insufficient for access control.

See [persistent dependencies and resumable history](MAINTENANCE.md) for the current write path, supported edits, index rebuilds, cold checks and rollback. For independent replay use `NativeSession(conn, incremental=False)`. In both modes `audit()` takes a shared lock while checking the complete account.

## One complete write and two different reads

The following uses temporary schemas. Set `ATTEDRA_DSN` to a disposable database where the test account can create schemas. Install the driver from `pyproject.toml`. For an entirely disposable local run, `bash scripts/run_conformance.sh --native` creates a loopback-only container and exercises these paths.

```python
import os
import psycopg
from attedra_ref.native import NativeSession
from attedra_ref.native_archive import export_archive, restore_archive
from attedra_ref.scratch import scratch_store
from examples.coordination import DIRECTIVE, populate

dsn = os.environ["ATTEDRA_DSN"]
with scratch_store(dsn, native=True) as store, psycopg.connect(store) as conn:
    s = NativeSession(conn)
    with s.batch():
        populate(s, "revised")
    assert len(s.outstanding(6, "P")) == 2
    assert len(s.outstanding(7, "P")) == 1
    assert not s.outstanding(8, "P")
    assert s.adoption(DIRECTIVE, 8)["standing"] == "captured"
    issued = s.chain_report("P", 6, property="acoustic_seal")
    required = s.chain_report("P", 6, "directed", property="acoustic_seal")
    assert [f["item"] for f in issued["findings"]] == ["door-105"]
    assert required["complete"] and not required["findings"]
    assert not any(s.audit().values())
    archive, receipt = export_archive(conn)
    with scratch_store(dsn, native=True) as fresh, psycopg.connect(fresh) as other:
        restore_archive(other, archive, trusted_sha256=receipt)
        assert NativeSession(other).recorded_history("P") == s.recorded_history("P")
```

Run from the repository root with `PYTHONPATH=reference:.`. For a persistent evaluation, initialize a **new** schema with [quad_schema.sql](../reference/quad_schema.sql) and explicitly bind the connection's search path to it. Use the matching driver profile. A legacy Session requires [schema.sql](../reference/schema.sql).

## Data and concurrency

1. Use `Design` methods through `NativeSession` to submit normalized integer ticks and resolved IDs. Typed calls intern Item identities. An ordinary property takes a JSON-domain value, including an exact Decimal, or a typed Item reference. A whole removal uses a JSON null. Empty strings normalize under the base rules. The transport rejects binary floating point.
2. `insert(record, at=tick, expectation=False)` accepts explicit quads, resolved project references, declarations, selection, connections, consideration, retirement and the worked directive. Supply the expectation flag only for a previously resolved expectation context. The host is responsible for reconciling the effective timestamp and context with the chosen tick. The complete [§13.9 example](../Design_Options.md#139-example-directive-and-capture) runs in [test_native.py](test_native.py). Explicit requirement bindings refer to the submitted expectation quads. Unsupported controls fail closed. Use `simulate` for conditional replacement.
3. Use one connection per concurrent worker. At READ COMMITTED a writer takes a schema-local table lock **before** reading assertions. It validates and freezes the difference, records actual typed values and receipts, adds expectation records and appends changed period snapshots in the same transaction. A failed batch aborts even if an inner write error was caught. An existing caller transaction retains commit control. Acquisition order cannot decide a tied issue. The lock serializes independent writers in one account and is a throughput limit.
4. `record(quad)` and `recorded_history(project)` are indexed point and latest-revision reads. `snapshot()` replays the recorded admissions to a detached Design. The typed `exact` view and `reviewed_basis` preserve different evidence. The former returns the resolved event. The latter returns a directive's full submitted basis, including external artifacts. `history` and `chain_history` reconstruct corrected periods. `audit()` checks receipt hashes, generated targets, revision linkage and the latest stored account against reconstruction with the separate SQL traversal. It cannot prove the shared resolution semantics.
5. The three tables remain Items, Connections and Assertions. Admission number, receipt and source format are storage metadata. The history source and internally generated expectation contexts use the reserved `@attedra/` prefix. Period revisions are versioned account snapshots with work addresses inside the payload. The snapshots are specific to this reference implementation. They are not a portable implementation of every normative begin, end, review and revise act. The prototype auto-detects carried work. Issuance is always a separate act.
6. Use `plan_removal(quad)` before `confirm_removal(plan)`. An eligible plan belongs to its issuing session and physical row. Confirm once or call `cancel_removal(plan)`. A stale attempt consumes the plan. Recreating an identical state requires another plan. The narrow physical removal path permits an unreferenced final state only if recomputation, including historical suppression, is unchanged. Prefix dependencies, controls and stale plans are protected. Use withdrawal or correction for ordinary changes. Keep the application approval ledger and any external dependencies under the same retention policy.

## Exchange coverage

| Operation | Individual native record via `insert` | Other path in the reference |
|---|---|---|
| Base or option state, whole removal, base expectation | State values, null removal or `expectation=True` on base | `state` and generated duties. Preserve the receipt for explicit order on a null removal |
| Set, line, combination, sub-option, consideration, registration, retirement | Declaration actions, `consider`, `register_selection`, `retire_option` | Typed declarations, `consider`, `register`, `retire`. A wire set has at most one Item steward |
| Connections and direction | `connect`, `disconnect`, `reconnect`, `direct_option` | `connection`, `direct`. Retain all referenced rows and the resolved frame |
| Withdrawal, cancellation, release, request, correction, issue, distribution, support and review | No general admission of these actions through `insert` | Typed operations and full native archive replay |
| Derived histories, assumptions and comparison policy | An individual state or directive cannot reproduce these | Use the complete archive with the matching reader and literal comparison profile. Exchange host policies, time mapping and projected comparison inputs separately |

Use `export_archive` and `restore_archive` for the complete native account. A different reader needs the original assertions, exact selectors and policy inputs to reproduce a derived comparison. A mixed-format index that would project a native whole removal into a legacy support is rejected. This profile does not define a portable import of every period or external comparison assumption.

New typed directives preserve `@bindings` even when the assigned issuer already agrees. Non-null projections retain explicit `@after` where available. The receiver accepts it on state, connection and direction records. The new receipt field `profile` selects the 0.3.3 projection and validation rules on replay. Older receipts lack the field and retain their original projection. This field is independent of the record’s origin format.

For a directive, inspect `reviewed_basis(ref)` for the submitted evidence and `reviewed_differences(ref)` for `missing_origins` and `changed_base` at admission. A timestamp with an offset requires the host to pass its resolved integer `cutoff_tick`. Backfills admitted later belong to `drift`. A cited artifact in a new wire basis must identify its edition. The host verifies that identity. See the [exchange tests](test_wire_fidelity.py).

## Rule admission and replay

An unversioned `insert` takes a 0.2.0 quad. An ordinary property containing the older `@carry` extension remains data, including on correction, projection and restoration. Chain reports identify the excluded origin as unsupported. Existing typed `state` calls author native rules. Use the wire interface when importing someone else's record. The two explicit forms below are alternatives for a new, attributed rule.

```python
session.insert({"origin_format": "0.3.0", "record": quad_record}, at=3)
session.insert(quad_record, at=3, origin_format="0.3.0")
```

The adapter accepts the same envelope or keyword. A fresh wire receipt binds its format. An archive uses the stored format and digest. Conflicting declarations or a cross-format retry at an occupied quad fail with `format_mismatch`. Use a new issuance for a new rule. A legacy projection that cannot preserve chain semantics returns `legacy_unrepresentable`.

A 0.3.3 wire receipt could have assigned 0.3.0 solely from the shape of a value. When that receipt lacks the writer's format choice the new reader returns `admission_unverified`. Retain the original with its matching reader, inspect the original document and obtain an attributable issuance before rebuilding in a separate store. Editing the old receipt would destroy the evidence needed to verify its history. Ordinary 0.2.0 receipts and typed rule admissions retain their existing replay paths. See [origin tests](test_chain_formats.py).

A typed [chain review](CHAINS.md#reviewing-a-derived-disagreement) stores the generated detection under `@x-detection`. Use `reviewed_basis` for its exact selectors and `exact` for the frozen comparison. Full native archive replay preserves that record. Standalone detection admission remains outside this profile.

## Native integrity checks

### Shared expectations

A typed directive that shares an outstanding wire expectation uses its exact base selector. Wire admission checks the adopting option's project, the effective tick after corrections, the property, the value and the continuing outstanding status. Two projects may support the same expectation. Withdrawing one project's directive leaves the other's support intact ([case O51](../Design_Options.md)).

The first directive must account for the entire target row. If it requires both a seal and a finish and a second directive reuses only the seal, the second directive names the seal property in both `@targets` and `@requires`. A whole-row target would overstate its support. Each property can be released independently.

For earlier mixed accounts, `record` retains the original receipt and any generated alias it named. Use the selector returned by `exact` or `outstanding` for new links. Previously issued aliases remain usable for support and release. The [identity regressions](test_duty_identity.py) include both orders of admission, historical reads and archive replay.

### Validation

Typed and wire writes check exact property selectors. A corrected value must resolve its citations and register the Items it introduces. An ordinary citation cannot create a Connection. Wire disconnect and reconnect acts require the appropriate prior state. Registration compares member sets, preserving order in other arrays.

For a partial withdrawal, `from` identifies the selected act and `act.target` identifies the issued carrier. For a generated value duty, use the expectation selector in `record(directive)["values"]["@requires"]` for release. The public duty and its stored expectation use the same selector. A generated carry rule retains the 0.3.0 format. Earlier receipts and historical period snapshots retain their original encodings.

Recovery verifies the required Item and Connection rows against replay. A correctly checksummed archive may still fail if an identity, admission or material history is inconsistent. Preserve the source with its original reader for reconciliation.

## Migration and rollback

Keep the source immutable during a rehearsal. `copy_legacy(source, empty_quad)` preserves all three tables, nested references, exact decimals, provenance and extensions. `copy_legacy(quad_copy, empty_legacy, reverse=True)` restores that legacy-only copy into a different, empty triple schema. Busy or occupied targets are rejected. An upgraded triple snapshot is a compatibility archive. Use its matching legacy reader after reversal. Starting native operations requires a separate normalized account. A legacy extension that happens to be called `direct_option` never acquires directive force.

For native rollback, preserve the current account with `export_archive` before switching readers. Store its digest separately in a trusted system. Only restore an authenticated source into a fresh schema. The digest covers the entire inventory irrespective of transfer order. The admission chain replays each decision against the account it saw, and current drift remains independently queryable. A mismatched receipt, unsupported comparison profile or inconsistent maintained history aborts the restore. The checksum alone cannot establish who supplied an archive. Retain separate backups for the host's application ledger, external artifacts and inbox. These are outside the three-table export.

Switch back to the paired legacy schema and reader for legacy recovery. Keep any newer native data and reconcile it before switching forward again. A triple-only view loses option evidence. This build offers no automatic production cutover, concurrent replication or general merge between independently edited stores.

## Boundaries for evaluation

- Never point a caller-owned production database at the conformance suite. Every database check uses throwaway schemas.
- The native profile starts with normalized context and authority decisions. It does not reproduce the full legacy Session ingestion grammar, every participant policy, every action ordering or every interpretation history. Use the [coverage map](OPTIONS.md) to identify exercised examples.
- Snapshot replay covers the account. Rebuilding history can revisit every distinct effective boundary in every active frame. History rows store complete changed revisions. See [scaling](../SCALING.md) for the measured cost and the design direction.
- [Chain checks](CHAINS.md) cover deterministic comparisons and bounded uncertainty. An incomplete or ambiguous read provides no proof of clearance. [Agent checks](AGENT.md) distinguish suggestion, host-authorized proposal and the owner's later decision.


## Compatibility with earlier builds

A forward copy requires a triple source and a quad destination. A reverse copy requires the opposite layouts and an entirely legacy account. A snapshot containing only legacy Items still needs the legacy reader. A mismatched pair fails with `schema_mismatch` before conversion.

Since 0.3.1 each wire `@bindings` entry must name an exact proposal in the directive’s basis and among the active origins of the selected design at admission. A superseded context or a different option cannot redirect the issuer, even when the assigned issuer already agrees. Verification of an older receipt with an inapplicable binding can fail. Keep the original reader and inspect the directive before migrating.

The 0.3.0 reader accepts a complete list of coequal `from` selectors and the `kind`, `connection` and `target` spellings of required acts in §13.3. Typed directives retain their complete origins. Existing dev1 typed receipts use their original projection during verification. Replay still checks every admission and period boundary. Earlier wire decisions with incomplete or contradictory origins may fail verification. Keep the matching reader and source database, inspect the cause and reconcile the records separately. Never edit a historical receipt to force import.
