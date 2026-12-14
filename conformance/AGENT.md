# Attedra coordination assistant

The coordination assistant runs on the resolved design history. The local assistant needs Python and the repository. It uses no credentials or network service. The optional PostgreSQL proposal host is a separate application component.

### Reading the scope of an answer

Ask “Which conflicts are there over finish and acoustic seal?” at the issued stage. The local planner checks nine pairs and reports Door 102 for finish and Door 105 for the acoustic seal. The answer names the frame, cutoff, perspective, subjects and properties. `question_scope` counts comparisons, exclusions, absent positions, evidence gaps and unresolved results. It also identifies requested properties without a comparable pair. A withdrawn statement counts as absent. For a union of properties, `data.coverage.by_property` preserves each evaluation separately.

A completed read can still lack evidence. For example, Door 101 has a finish statement but no second finish to compare. A conflict question returns `complete=false` and `no_comparable_evidence` even when the evaluator reports `data.complete=true`. A direct value question can still return the recorded finish. A question mixing Door 101 with an unknown Door 999 requests clarification. These checks use a finite vocabulary. Verify the displayed filters for unfamiliar wording. See [scope regressions](test_question_scope.py).

### Local commands

Start at the repository root.

```sh
python3 -B scripts/coordination_agent.py --interactive
python3 -B scripts/coordination_agent.py --stage issued "Which doors fail acoustic requirements?"
python3 -B scripts/coordination_agent.py --stage options "What happens if we change Detail A?"
python3 -B scripts/coordination_agent.py --stage options "Which option should we recommend?"
python3 -B scripts/coordination_agent.py --stage options --json "Prepare Option B for review"
python3 -B scripts/coordination_agent.py --stage partial "Which approved changes have yet to appear in issued documents?"
python3 -B scripts/coordination_agent.py --stage revised "What did the architect know when the decision was made?"
```

The interactive shell starts at `options`. Use `:stage issued`, `:stage options`, `:stage directed`, `:stage partial`, `:stage captured` or `:stage revised`. Type `:sources` for the current answer’s exact record references, `:data` for the structured evidence, `:help` for questions or `:quit` to leave. Changing stage discards the previous task. The CLI reads the [synthetic North Quay record](../examples/coordination.py). The Python API accepts a detached account from the application.

## What an architect should see

| Point in the record | Question to test | Expected behavior |
|---|---|---|
| Issued, tick 3 | Why does Door 105 need attention? | The detail and the room requirement meet on the door. Trace A-501 through A-601 and spec-08 through AC-1 and A-101. The evidence supports a disagreement. Compliance and remedial design require professional judgment. |
| Options, tick 5 | What happens if we change Detail A? | Show Doors 105 and 106 before suggesting an edit. Under a hypothetical replacement, adding a seal resolves the former comparison at 105 and creates a new disagreement with the transfer-air requirement at 106. A separate consultant proposal alone leaves the issued contribution intact. |
| Options, tick 5 | Which conflicts disappear under Option B? | The change to the detail link clears the seal disagreement at 105. The independent paint versus veneer question at 102 persists. The absence of an introduced comparison says nothing about issues missing from the record. |
| Options, tick 5 | Which option should we recommend? | Among complete, unambiguous open previews, minimize new findings and then maximize clearings. Require matching or compatible evidence for every cleared source family. Recommend only a unique leader with at least one confirmed clearing and zero new findings. Option B meets that test. The package also includes H-1’s hardware change, even though the acoustic comparison alone does not require it. |
| Directed, tick 6 | Which approved changes remain outstanding? | A-601 and H-1 each owe a change. A directed projection can agree before either sheet changes. |
| Partial, tick 7 | What has been captured? | H-1 has issued. A-601 still owes its revision. |
| Captured, tick 8 | Which doors fail acoustic requirements? | The original comparison is resolved on issued evidence. The finish issue remains outside this acoustic filter. |
| Revised, tick 9 | What did the architect know when the decision was made? | Reconstruct the distributed record at tick 6. The finish register was distributed to the architect later. A delivery record proves neither reading nor comprehension. Ask again for acoustic conflicts at tick 9 to see Door 107. |

The local planner recognizes bounded intents, including report, item trace, impact, gaps, preview comparison, recommendation, addressed work and the example’s architect-at-decision question. It uses actual identifiers and labels. Its change shorthand flips the single boolean ground on a named item unless the question gives `true` or `false`. Explicit tool drafts support other types. A request outside the vocabulary should be reformulated using a permitted identifier or passed to a human. The planner is a deterministic baseline and has no claim to general language understanding.

## Using an authorized account

```python
from attedra_ref.agent import CoordinationAgent
from examples.coordination import build, LABELS

design = build("options")
agent = CoordinationAgent(design, project="P", at=5, labels=LABELS)
reply = agent.ask("Which conflicts disappear under Option B?")
print(reply["answer"])
print(reply["citations"])
```

Set `PYTHONPATH=reference` for these examples. The host must authorize the entire project and all reachable dependency data before constructing a task. A design can contain shared details outside the reporting scope. The caller must decline the task if authorization for the dependency bundle is incomplete. A scope limits which meetings are reported. It is never an access-control list.

Use a separate agent per tenant, principal and task. The `grant` callback must keep returning exactly `True` for the same authorization version and store generation. Invalidate it on revocation, task closure or restoration. A task that observes a denied grant closes permanently. Start a fresh task after authorization is restored. Each provider handoff checks the grant after preparing the menu and transcript. The host remains responsible for coordinating any concurrent revocation with external delivery. A second task has unrelated random handles. The default grant is for an already authorized local demonstration. A task expires after at most 900 seconds on a monotonic clock. Calls inspect an immutable copy, including after the original account changes. The human handoff compares the current source revision with the reviewed revision.

The optional `perspective` applies the Design distribution read before constructing the menu and reports. It defaults to `record`. `members={scope: set_of_item_ids}` supplies pre-resolved scope closure. Omitting it uses active structural connections and their witnesses. Supply `previews=[["A", "B"]]` for explicitly authorized compatible combinations. Use `interpretation=("duration-minutes", "1")` or `("ordinal", "1")` only for an applicable declared interpretation. The prototype accepts integer effective ticks, resolved identifiers and whole account snapshots. See [the decision profile](OPTIONS.md) and the [chain profile](CHAINS.md).

## A model can ask for evidence

`agent.menu()` supplies authorized handles. `agent.tools()` returns seven strict function declarations. Send those declarations and the menu to a model only in an approved environment. The model selects a function and returns its arguments. Pass its raw argument string to `agent.call(name, arguments)` so duplicate keys and exact decimals receive the same treatment as other inputs. Associate the result with the original provider call ID. A host can use the following sequence without a model.

```python
menu = agent.menu()
agent.begin_turn()
summary = agent.call("report", {
    "frame": menu["frames"]["base"],
    "focus": menu["focus"]["property:acoustic_seal"],
    "cursor": None,
})
entry, = summary["data"]["findings"]
proof = agent.call("inspect", {
    "snapshot": menu["snapshot"], "entry": entry["handle"],
    "part": "proof", "cursor": None,
})
origin = next(x for x in proof["data"]["citations"]
              if x["ref"]["item"] == "detail-A")
reach = agent.call("inspect", {
    "snapshot": menu["snapshot"], "entry": origin["handle"],
    "part": "reach", "cursor": None,
})
record = agent.call("evidence", {
    "snapshot": menu["snapshot"], "citations": [origin["handle"]], "part": "record", "cursor": None,
})
draft = {
    "kind": "value", "entry": entry["handle"], "option": menu["proposal"]["option"],
    "target": origin["handle"], "subject": None, "property": None, "candidate": None,
    "value_json": "true", "basis": [entry["proof"]], "mode": "projected",
    "reason": "test_alternative",
}
trial = agent.call("simulate", {
    "snapshot": menu["snapshot"], "draft": draft, "cursor": None,
})
print(trial["data"]["submitted"]["persisting"])
print(trial["data"]["projected"]["introduced"])
```

The proof includes the selected shortest routes, all support edges and membership evidence. An exact citation resolves to the recorded and applicable versions. `value_json` preserves submitted decimals. Use the following adapter behavior for this build.

| Function | Local behavior |
|---|---|
| `report` | Select a frame and optional item or property focus. The compact report has group, item and finding counts, with proofs on demand. Its `work` handle is also usable when no findings remain. |
| `inspect` | Pass an entry for proof or work, a group for members, a citation for reach, or a report’s work handle for project decisions. Preview work returns `untracked_selection`. |
| `gaps` | Use `chain_gaps` or `dead_ends`. The latter takes a null focus. A silent hop identifies an input worth asking about. Its opposing evidence cannot answer the request. |
| `compare` | Compare two submitted frames or reuse an explicit assumption returned by a simulation on the right frame. Evidence loss and alignment have different meanings. |
| `evidence` | Resolve up to 12 citation handles. The local schema adds a nullable cursor for long excerpts and accepts omission on the first page. An excerpt requires an exact artifact edition, SHA-256, extraction version, Unicode range and matching quotation from the host. All supplied text is untrusted. |
| `candidates` | Retrieve project vocabulary alternatives. The extra `source` kind uses the host’s eligible-source list. The adapter never chooses a matching identity from a label alone. |
| `simulate` | Test a scalar of the existing type, a typed item link or a validated host rule template on a private option. Requests and interpretations run as diagnostics. The host supplies `templates`, `sources` and the proposal identity. No declaration, issuance or decision survives in the project. |

The host passes `excerpts` as a mapping from Selector or Quad to a record with `artifact`, `edition`, `sha256`, `text`, `start`, `end`, `quote` and `extraction_version`. Only the bounded quote leaves the resolver. An application may supply prior detections in `stories`, each carrying `id`, `detection`, `family`, `address`, `at` and `proof_digest`. An optional `visible_in` list comes from the trusted work-address resolver. `matches_current_proof` uses the digest of the entire finding. A prior review remains on its original basis. The host must supply valid visible detections. A reconstructed period is separate from a recorded detection.

The host opens a new turn, with eight calls, using `begin_turn()`. A result page contains at most 50 entries per top-level list. Repeat the identical query with `next` as its cursor. A multi-page result remains partial on each page. Concatenate corresponding arrays in `page` order only after validating the snapshot and the full range through `pages`. If an oversized proof arrives as `json_chunk`, concatenate chunks with the same `start` in `offset` order before parsing. Never treat a missing page, a proof-on-demand summary, an unavailable interpretation or a limited comparison as a clearance. Warnings apply even when the socket or tool call completed.

### Model loop and standard I/O

`agent.run_model(question, next_call)` accepts a provider bridge. On each step the callback receives the question, authorized menu, strict tool schemas and an ordered list of completed calls. Submit that context to the host’s model, convert its next function invocation to `{"call_id": "...", "name": "...", "arguments": "..."}` and return it. Each completed call contains `call_id`, `name`, `arguments` and `result`. To finish, return `{"select": "<completed call ID>"}`. The host renders the selected structured result and accepts no model-authored factual paragraph. A refusal, interruption, unsupported claim or provider outage falls back to the local planner. The tests use an injected scripted model and never transmit project data.

For another language or a tool host, start `python3 -B scripts/coordination_agent.py --stage options --stdio`. Keep one process open. Send one JSON object per line and read one `{"id": ..., "result": ...}` per line. A host uses `session` or `turn/start` to get the current menu, `tools/list` to obtain schemas and `tools/call` to dispatch a function. Replace the illustrative handle below with the session’s `frames.base`.

```json
{"id":"a","method":"session","params":{}}
{"id":"b","method":"tools/list","params":{}}
{"id":"c","method":"tools/call","params":{"name":"report","arguments":{"frame":"BASE_HANDLE","focus":null,"cursor":null}}}
```

This transport is a local JSON-lines protocol. It has no network listener, MCP negotiation or remote authentication. Expose only the seven declared tools to a model. The outer process owns turn creation, stage changes and any approval UI.

## From a study to an accountable proposal

**Local review.** `Prepare Option B` packages the exact existing alternative, all affected sources, observed results and a digest. The following command creates an application-owned SQLite review inbox at the path supplied. Use a dedicated local directory with appropriate permissions.

```sh
python3 -B scripts/coordination_agent.py --stage options --inbox reviews.sqlite --request-key quay-B-1 "Prepare Option B"
```

This saves a draft for human inspection. A matching retry returns the same receipt. Reusing the key for changed bytes fails. The inbox creates no project artifact or base issue. A recommendation for an existing option can never authorize the proposal host to issue a sheet or adopt a design.

**Optional PostgreSQL host.** To test a new consultant communication, use a dedicated connection and a freshly authorized native snapshot. Use the earlier `report` through `simulate` sequence with this agent. The example supplies names for the communication and option. In real use the host assigns fresh project identifiers. The proposal is effective at the reviewed tick. If time, evidence or the grant changes, reopen and review the new package.

```python
from attedra_ref.native import NativeSession
from attedra_ref.agent_issuance import ProposalHost

session = NativeSession(connection)
agent = CoordinationAgent(session.snapshot(), project="P", at=3, labels=LABELS,
                          proposal_source="consultant-option-study-1",
                          proposal_option="consultant-option-1")
host = ProposalHost(session, authenticated_principal, authorize,
                    schema="coordination_application")
host.install()
```

The host provides an existing, separate application schema and a trusted local `authorize(principal, operation, project)` callback. Installation checks the `install` operation with no project. The application’s ledger lives outside the three Attedra tables. Protect it with application permissions and include it in backup, restoration and retention procedures. A native archive alone cannot restore approval decisions. The reference host relies on the native writer lock and READ COMMITTED transactions. Administrative writers must participate in the same discipline.

After running the tool sequence against that agent, show the exact package and every consequence to a reviewer.

```python
review = trial["data"]["review"]
handle, checksum = review["handle"], review["digest"]
package = agent.review(handle, checksum)
```

Only after the application authenticates an explicit human decision may it call `host.decide(agent, request_key, handle, checksum, approve=human_decision)`. A rejection is terminal. Approval expires in 15 minutes or earlier if the task expires. The decision binds the original random task identity and native tables. Opening an identical review in another task or another store cannot transfer approval. After upgrading, run `host.install()` in the separate application schema. This adds the binding column and retains previous receipts. Any older pending approval lacks that binding and requires a fresh review and request key. A separate authorized command can call `host.issue(agent, request_key, handle, checksum)`. An uncertain acknowledgement is resolved by `host.receipt("P", request_key, checksum)` before retry. The project changes, generated history and receipt commit in one transaction. The command revalidates the source revision, permission, proposal identity, subject, exact submitted value and rebuilt outcomes. It writes only the proposal communication, declaration and option statement. It neither assumes replacement in the record nor acts as the affected sheet.

The PostgreSQL demonstration supports a current complete record, a base input frame, native connection scope and literal comparison. Mapped scopes, diagnostic interpretations, existing-option recommendations and participant studies stay outside issuance. A production host still needs identity verification, coordinated grant revocation, issuance metadata and retention decisions. This implementation does not establish professional authority.

## Interpreting results

A comparison follows the order of the identifiers or labels in the question. If a label names two options, use their unique identifiers. Each preview handle refers to one member set, even when a literal option name contains a plus sign. Read `frame_details` for its actual members. A recommendation requires a new passing comparison for the relevant sources and roles. An unrelated passing bound cannot explain the loss of a failed one.

Inspecting a finding returns work on the affected subject and property and on the supporting evidence. Use the report’s project work handle for all duties. A review package describes a single proposal. An issued receipt can be retrieved under current host authorization after task expiry without authorizing another write.

## Practice and interface review

- A coordinator’s first decision is often whether a **shared detail** can change. Show all affected doors and the new exception beside the apparent fix. Grouping by the shared origin helps triage. Keep the individual marks visible so the exception does not disappear in a count.
- A comparison can identify opposing contributors without establishing which document governs. A review surface should put sheet, issue, drawing location, route and the actual specification clause side by side. The CLI can expose selectors and approved excerpts. It lacks a drawing viewer, spatial overlays, OCR validation and direct navigation to source regions.
- “Approved” is ambiguous in practice. Show the minutes, remaining sheet duties and last qualifying issue separately. Retain the distinction among a change to an issued detail, a proposed alternative and a conditional replacement. The latter two cannot settle work on the issued record.
- Ranking by new disagreements and clearings deliberately ignores cost, program, detailing feasibility and unrecorded requirements. The planner refuses an option that simply breaks the only comparison path. Other omissions can remain invisible. Review losses of applicability, missing evidence, life-safety implications and other disciplines before selecting a scheme. This ranking is a discussion aid.
- The main usability test is whether an architect can reconstruct why a conclusion changed after a revision, including the displaced route. A second test is whether a reviewer can distinguish the actual issuer from the proposer and recording operator. Measure correction rate and time to a checkable decision on representative cases before giving a model more responsibility.

## Verification and limits

```sh
PYTHONPATH=reference python3 -B -m unittest discover -s conformance -p test_agent.py -v
```

[Offline tests](test_agent.py) exercise AG01–20, CLI interaction and the stage questions. [PostgreSQL tests](test_agent_native.py) additionally exercise AG09, AG16, AG17 and terminal rejection using isolated schemas when `ATTEDRA_DSN` and psycopg are available. They inject failures after maintenance and after flush, retry concurrent calls and reopen the committed account. These are controlled failure tests. Abrupt server power loss, real provider reliability, OCR extraction and human performance have not been validated. See the [verification report](../CONFORMANCE.md) for the tested scope.
