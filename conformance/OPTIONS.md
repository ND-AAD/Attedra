# Checking design options

The [0.2.0 specification](../Design_Options.md) is the contract. Use this page to trace a decision from the evidence reviewed to the obligations it creates and the base issues that eventually meet them. The coverage table maps each of the 54 acceptance cases to executable checks and identifies where storage or chain evaluation is necessary.

## Reading a changed disagreement

A chair reviewed oak versus steel. A new schedule now says pine. The earlier episode keeps the chair’s review and a `superseded` boundary. The pine versus steel episode links back and awaits review. The disagreement has continued throughout. An identical reissue alone does not split it. If order is unresolved at the review tick, inspect `review_ties` at that tick.

The [history tests](test_history_fidelity.py) also exercise all possible first alignment dates, two independent supports with one directed owner and the links back to directed work when cancellation returns an issue to its option.

## Late pair evidence and the last selected element

A directive at tick 4 requests a connection. A later import proves a builder already connected the pair at tick 2. The directive remains readable with its original requirement and drift. The corrected history reports capture at 4. Inspect `adoption(ref, at)["pair_captures"][need.expectation]` for the candidate witnesses. Each includes `directive_at`, capture time `at`, `issued_at`, `issuer` and the exact `evidence` selector. Check the corresponding `duties` standing before treating a candidate as definite. Missing evidence never proves disconnection. The freshness rules for document issues and withdrawals still apply.

When the last element of an option is directed through a sub-option, the source option resolves. A matching local disagreement ends with `handed_over` and its directed successor cites that period. Earlier reviews stay with the predecessor. A replaced opposing carrier or retirement without transfer keeps the ordinary resolution ending. See [O56–O58 and variants](test_option_gaps.py).

## Registered previews

For a nonempty selection, pass the quad returned by `register` as `members` in a preview. Registering an empty selection returns `None`, the base address. The registration must exist in the requested project by the read cutoff. The chain report returns sorted members and the original selector in `frame.design.registration`. Historical request lookup uses those members from the earliest applicable tick. A name registered at tick 3 can identify a preview that already answered a request at tick 2. Reading through that name before tick 3 fails with `unavailable_at_cutoff`. See [the preview tests](test_preview_frames.py).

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

## How to reproduce the checks

The direct decision traces and adapter use the Python standard library. The full runner starts a disposable PostgreSQL database, exercises the native session, and then runs the legacy fixtures. The native suite also reuses the direct traces in fresh stores, including the cases that construct two independent accounts. Count those cases once when reporting behavioral coverage.

```bash
PYTHONPATH=reference python3 -B -m unittest discover -s conformance -p 'test_design.py'
PYTHONPATH=reference python3 -B -m unittest discover -s conformance -p 'test_options.py'
PYTHONPATH=reference python3 -B -m unittest discover -s conformance -p 'test_adapter.py'
bash scripts/run_conformance.sh --native
bash scripts/run_conformance.sh
```

| Surface | Evidence and use |
|---|---|
| [Base Session](../reference/attedra_ref/api.py) | Uses `reference/schema.sql` and triple inputs. Its original fixture results and regressions remain independently testable. |
| [Wire adapter](../reference/attedra_ref/adapter.py) | Convert with `from_legacy` or `from_native`, then inspect `quad`, `dependencies` and `replay_status`. Round-trip the record format and decimals with `import_record(export_record(record))`. Triple conversion uses `to_legacy(record, index=...)` and returns a limitation when a target cannot be represented. Protect opaque `@x-attedra-0.2.0` evidence under §10.4.4. |
| [Direct decisions](../reference/attedra_ref/design.py) | Read all candidates per Field, freeze a reviewed difference, inspect adoption, and reconstruct corrected history. `simulate` substitutes one proposed property without recording work. `delta` compares source coverage, properties and findings between designs. |
| [Addressed work](../reference/attedra_ref/design_history.py) | Build one period per local unit. Work lists inherit matching lower records with their reviews. `transition_check` replays the inventory and checks the membership and evidence dates of maintained periods. |
| [Native session](../reference/attedra_ref/native.py) | Use a separate database initialized with [quad_schema.sql](../reference/quad_schema.sql). Public decision calls are replayed from recorded admissions. `recorded_history` reads the stored revision, `history` reconstructs it and `audit` checks the revision sequence and current result. |
| [Archive](../reference/attedra_ref/native_archive.py) | Preserve the matching 0.1.0 store and reader. Test a copy, verify a trusted archive in a fresh destination and retain later native admissions separately if reverting. |
| [Chain history](../reference/attedra_ref/chain_history.py) | Use the chain evaluator for effects across documents. These checks are marked separately below. |

## Reading the evidence

- **Issue and decision clocks.** `exact(quad)` preserves the received assertion. `correct` reconstructs the current account, including earlier event-time frames. It can replace a statement, mark it erroneous, cite an existing relocation, or amend a decision's effective tick. `cancel` ends support from its own tick. It leaves earlier captures intact.
- **Uncertain position.** `read` retains candidate origins. Use `outcomes` for a joint question about properties from tied issues. A candidate uses the same order across the entire issuance. The method returns a limitation with the affected records if its order budget is exceeded. O06 demonstrates why a Cartesian product of property answers would fabricate results.
- **Distribution.** Issue the self-description at `Quad(communication, context, communication, None)` with `issue`, then add later recipients through `distribute`. `participant` reports visible positions, requests, directives and exclusions at the selected cutoff. The date of a visible statement stays its issue date. `governing` reports issued values and live obligations separately. A participant report reconstructs the evidence available under recorded distribution. It cannot establish what a person read.
- **Adoption.** `direct(..., requires=reviewed)` checks the proposed difference at admission. A late record can change `drift` and a later preview. Between acceptance and fulfillment the adopted positions continue to derive from the admitted requirements. `adoption` distinguishes issued, released, withdrawn and outstanding duties. Its `stale` selectors identify a sub option’s basis no longer carried by its source.
- **History.** `history("P", mode="option", option="X")` returns only periods owned by X. `work(20, "option", "P", "X")` includes inherited work. Use `work_address` for a review’s fourth coordinate. A review belongs to the specific addressed conflict period. Hand-over retains a link to the prior period and closes it. The receiving frame needs its own review.
- **Limits.** A preview can answer comparisons and requests. Work, history or a transition check at that preview returns `untracked_selection`. A rejected decision leaves the previous account intact. A correction changes the reconstructed history. The durable sequence of prior revisions lives in the native store.

## Coverage by acceptance case

The keys below refer to [D · decision traces](test_design.py), [H · event histories](test_options.py), [W · wire adapter](test_adapter.py), [N · PostgreSQL](test_native.py) and [C · chain history](test_chain_history.py). In D and H the test names normally contain the case number. The table names the relevant test topic where an earlier trace covers a later case.

| Case | Checks | Observable result under test |
|---|---|---|
| O01 | W, D, N | Round-trip the legacy corpus, distinguish opaque controls, retrieve all three quads and rehearse a legacy copy and recovery. Malformed inputs remain identified as rejections. |
| O02 | D | Parent closure, rival exclusion, cross-project rejection and permutation invariance. |
| O03 | D | Sparse local changes preserve inherited fields. Null remains asserted. |
| O04 | D, H | Distinguish withdrawal, erroneous correction, earlier carrier, return to base and relocation. Keep raw originals. |
| O05 | D | Equal values merge origins. Rival interpretations of the same field remain candidates. |
| O06 | H | Preserve both feasible whole-issue orders, enforce explicit sequence and return a bounded-search limitation. |
| O07 | D, H | Separate proposing and owing sources, exercise one conditional replacement and reject stale evidence. C exercises the downstream design comparison. |
| O08 | D, H | Reject a stale target even after an equal reissue. Retain the review basis and reject later edits on a closed line. |
| O09 | D, H | Preview fulfillment precedes the base issue. Receipt of a directive and receipt of the issue vary independently. |
| O10 | D, H | Keep concurrent duties, unequal requirements and exact capture dates. |
| O11 | H, C | Joint preview writes nothing. Accepting one proposal begins a record in the other option, including the room route in C. |
| O12 | C | Identify the lost route and its displacing link even when the surviving evidence is all base. |
| O13 | D, H | Inherit only the matching addressed record and its review. Reject a review written to the wrong address. |
| O14 | D, H | Reconstruct earlier conflicts, preserve admission evidence and identify drift. Reject a first incomplete decision. |
| O15 | D | Scope reachability changes with a line. Base inventory remains independent. |
| O16 | N | Reject removal of an uncited historical suppressor and reject confirmation against a changed account. |
| O17 | D, H, N | Retry decisions and canonical selections, race two writers, reject an occupied target and roll back the batch. |
| O18 | H | A decided part can still capture after its source retires. Base work stays open. Retiring the entire set requires no issuance. |
| O19 | H | The finding is open, ambiguous and then ended, with both possible ending dates retained. |
| O20 | H | A corrected date reconstructs earlier history. A genuine reversal preserves previous capture and issued positions. |
| O21 | D, C | Direct a selected part with its inherited substrate and leave the remainder undecided. Check the downstream example separately in C. |
| O22 | H | Share base issuance metadata across lines and reject a local self-description. |
| O23 | D, H | Whole removal masks a later new property and records its selector. A second removal aligns the sides. |
| O24 | D, H | Report the Item addition, scoped inventory and required connection with unchanged issued base. |
| O25 | D, H | Propagate a shared-parent correction. Include a combination only in compatible previews. |
| O26 | D, H | Five separate obligations, empty property versus whole removal, and the same issued base as an independent control store. |
| O27 | D, H | End a same-author conflict by withdrawal or fulfillment. Preserve the other unmet projection. |
| O28 | D, H | Close alternatives and their children, then relate a reopened child’s period to its previous one. |
| O29 | H | A later declaration starts the finding. Capture changes the evidence within the same period. |
| O30 | D, H | Preserve masked duties, multiple inherited candidates and later issued revisions. |
| O31 | D, H | Name ancestors, adopt the child override once and preserve two named rivals. |
| O32 | D, H | Require connection changes and exact document withdrawals. A different document may issue the connection. |
| O33 | D | A consultant can propose a change owed by a different issuer. Only that issuer’s statement captures it. |
| O34 | D, H | A zero-difference adoption captures immediately. Independent support survives cancellation. |
| O35 | D, H | Require both parents before adopting a combination. Report the outstanding combination and share existing parent duties. |
| O36 | D, H | Hand a single removal conflict to the directed design and then to base. No duplicate in the untouched option. |
| O37 | D, H | Keep another document’s requirement visible against removal and close that record at withdrawal. |
| O38 | D, H | Transfer a clearing to the directed design while the base story continues until actual alignment. |
| O39 | D, H | Resolve or reopen a source through partial choices. Retain the historical basis when a source restates a selected element. |
| O40 | D, H | A sub option can own a disagreement or clear its source’s disagreement. Cancellation permits a new selection. |
| O41 | D, H | Parent-only removals remain obligations and conflict with the other child’s required additions. |
| O42 | H | Renewing a fulfilled demand creates a distinct unit with fresh evidence. |
| O43 | D, H | Capture in both orders or withdraw the slower child. The parent waits for all active duties. |
| O44 | D, H | The partial choice receives only the matching base review. O19 exercises uncertainty about agreement. |
| O45 | D, H | Local terminal evidence suppresses inherited work. A projected answer never fulfills. |
| O46 | D, H | Include the inherited origin, require a local act’s premise, and reject duplicate selectors and partial rivals. |
| O47 | D, H | Preserve the first issued answer separately from the later release. |
| O48 | D, H | A retired selection rejects both additions and omissions. |
| O49 | D, H | A backfilled parent changes earlier child history. The accepted difference remains frozen. |
| O50 | N | Restore a drifted admission in two input orders, replay it, reject a first incomplete decision and fail a corrupted receipt. |
| O51 | D, H | Shared expectations retain independent project supports. Only the active decision captures the later base issue. |
| O52 | D · O23 and O37 | Distinguish null, populated and whole removal duties. A restoration must follow its actual removal. |
| O53 | D · O35 | An automatically previewed combination requires its own directive. |
| O54 | D · O32 | Withdrawing an old carrier cannot capture a pending withdrawal. Only the live carrier qualifies. |

## Temporal review and residual risks

1. **Backfill and admission use different evidence.** Sorting imports by event date would reassess a valid historical directive against records unavailable when admitted. Preserve admission receipts, separately rebuild the effective account, and compare both. The native archive test checks this distinction.
2. **Ambiguity affects only some questions.** Two possible positions may establish the same conflict. A family disappears only when its eligible comparisons agree that it is absent. Use the candidate orders for multi-property questions. This profile evaluates integer ticks and explicit order edges for tied issues. It does not exhaustively enumerate every possible interval or order among interacting controls. Unsupported control ties must remain visible as limitations in the affected read or audit.
3. **Reconstruction cannot prove itself correct.** The direct audit replays the same comparison rules and independently checks interval membership, ownership and evidence dates. Shared mistakes in those rules can survive replay. The hand-written expected histories and the separate issued control account in O26 guard against this failure. Compare stored revisions with a fresh reconstruction after import.
4. **Evidence scope matters.** The typed model assumes resolved Items, projects and line declarations, explicit audiences, literal typed equality and already normalized integer ticks. Missing distribution excludes the communication in a participant read. Publication disputes, delegated authority and access control need application-level treatment. The direct API supports addressed conflict reviews, a narrow request form and explicit corrections of statements or decision dates. It does not implement every policy, deadline, correction form or participant rule in the base specification.
5. **Cost grows with history.** The reference implementation favors reproducibility over throughput. Each effective boundary can touch every active frame. Use a native batch for related writes. `Design(maintain=False)` defers materialization until a work, history, review or audit read. This is a replay optimization. Production deployments need measured limits and dependency-aware maintenance.

These tests exercise the named histories within the stated profile. They do not establish a full §10.5 conformance claim. Record the release, fixture results and any limitations alongside each deployment.
