# Checking design options

The [0.2.0 specification](../Design_Options.md) is the contract. The software here separates three questions. Can the legacy records survive conversion? Can the physical key represent the same submission in three designs? Do the decision rules produce the intended answers in small, ordered histories?

## Door 105 from proposal to capture

Run the example from the repository root with `PYTHONPATH=reference python3`. The numbers are ordered event ticks in this example. Contexts and source identities have already been resolved.

```python
from attedra_ref.design import Design, Field, Quad

d = Design()
d.declare(Quad("seal-A", "Monday", "minutes", None), 1, "P", "seal-options")
d.state(Quad("door-105", "Monday", "A-501", None), 1, {"seal": False})
d.state(Quad("door-105", "Tuesday", "A-501", "seal-A"), 2, {"seal": True})
reviewed = d.difference("seal-A", 4)
decision = d.direct(Quad("P", "Thursday", "minutes", None), 4, "seal-A", requires=reviewed)

seal = Field("door-105", "A-501", "seal")
assert d.read(4)[seal][0].value is False
assert d.read(4, "directed", project="P")[seal][0].value is True
assert d.standing("seal-A", 4) == "accepted"
assert len(d.outstanding(4, "P")) == 1

d.state(Quad("door-105", "Friday", "A-501", None), 5, {"seal": True})
assert d.standing("seal-A", 5) == "captured"
assert not d.outstanding(5, "P")
print(d.adoption(decision, 5))
```

The final duty cites the Friday issue. The selected comparison on Thursday does not supply that evidence. For the partial version of the decision see [§13.9](../Design_Options.md#139-example-directive-and-capture).

## Reproduction

```bash
PYTHONPATH=reference python3 -B -m unittest discover -s conformance -p 'test_design.py'
PYTHONPATH=reference python3 -B -m unittest discover -s conformance -p 'test_adapter.py'
bash scripts/run_conformance.sh
```

The first two use only the Python standard library. The third also runs the PostgreSQL storage and isolation checks in [test_runner.py](test_runner.py) and all T fixtures. The checks in the first two commands are included in the third. Do not add them twice.

| Surface | Contract and evidence |
|---|---|
| [Base Session](../reference/attedra_ref/api.py) | `reference/schema.sql` only. Triple inputs on base, all original T fixtures and the regressions. |
| [Wire adapter](../reference/attedra_ref/adapter.py) | Use `from_legacy` or `from_native`, then `quad`, `dependencies` and `replay_status`. `import_record(export_record(record))` restores the format and exact decimals. Legacy view conversion uses `to_legacy(record, index=...)` with typed quad keys, returning a limitation if an exposed target cannot be represented. The native evidence extension `@x-attedra-0.2.0` holds opaque JSON text and requires §10.4.4 protection. |
| [Native storage](../reference/quad_schema.sql) | New empty schema only. Three tables with endpoint and coordinate foreign keys, source format, JSON payload checks and null-safe quad uniqueness. SQL null is distinct from JSON null. No in-place alteration of a legacy database. |
| [Decision model](../reference/attedra_ref/design.py) | `Quad` and `Selector` preserve exact identities. `read` returns all applicable candidates per `Field`. `work` derives direct findings, addresses, clearings, duties and requests. `direct` can check a reviewed difference at admission. `drift` compares it against current reconstruction. `simulate` returns a conditional comparison with no recorded effect. |

## Coverage by history

The test names in [test_design.py](test_design.py) name the relevant source cases. A history can exercise part of several cases. This table describes the assertions actually made, including connections to the later counterexamples.

| Cases | Exercised in code |
|---|---|
| O01–O05, O17 | Round-trip inputs from all T fixtures, detect typed collisions, test exact references, replay, parent closure, same-set and cross-project rejection, sparse inheritance, explicit null, withdrawals, equal origins and ambiguity. |
| O07–O10, O33, O42, O45 | Distinguish proposer and owing sheet. Reject stale simulations. Check local fulfillment, exclusion of projections, terminality and fresh capture after a historical answer. |
| O13–O15, O23–O26, O36–O38, O44, O49, O52 | Compare base, option and directed findings and their owners. Check earlier history after backfill, whole-Item removal, ordered restoration, additions, reachability, removal-related work and clearings. |
| O21, O27–O32, O34–O35, O39–O41, O43, O46–O48, O51, O53–O54 | Check concurrent directions, adoption by nested and partial options, evidence for required acts, captures in both orders, releases, projection by project, retirement, withdrawn and stale carriers, and a combination requiring a separate decision. |

## Remaining implementation work

The option model is an executable interpretation of direct decisions. It assumes a single writer, resolved identities and eligibility, ordered integer event times, the record perspective and literal equality. It uses in-memory events and recomputes affected answers. Its obligation identifiers stand in for native expectation records. Its input methods do not parse the complete §13 control grammar. The base fixture runner does not send native option events through the PostgreSQL Session.

The following are still needed before a full implementation claim under §10.5.

- Integrate the native writer, typed control validation, exact reference discovery, correction and removal plans, serializable registration and accepted-archive receipts. Include the concurrent and recovery variants of O04, O14, O16, O17, O20 and O50.
- Incorporate event intervals and feasible tied orders, participant distribution, independent supports, named interpretations, standing policies and corrections into every design. Exercise O06, O09, O18–O20, O22 and O34 in that path.
- Persist addressed detections, reviews, relationship changes, clearings, local expectation endings and begin/end revisions. Audit I-17 in each address, including O13–O14 and O36–O49. Derived direct findings are insufficient evidence of recorded history.
- Test all acceptance histories via the same native API. O11, O12 and the downstream chain portions of O07, O16 and O21 require the chain revision. No chain or live-agent behavior is counted here.

