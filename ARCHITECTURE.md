# Attedra architecture

[Overview](README.md) · [Specification](Attedra_Specification.md) · [Design options](Design_Options.md) · [Verification](CONFORMANCE.md) · [Roadmap](ROADMAP.md)

The design goal is a reliable handoff. One application records a decision. A second application, or an agent starting a new task, can establish which parts were carried out and cite the evidence for each answer. The project record has to survive a change of software, model or team.

This guide describes the **0.3.4.dev1 reference implementation** and identifies the parts of that goal still under investigation. The **0.2.0 specification** defines the common contract.

## What belongs where

| Layer | Responsibility | Where to inspect it |
|---|---|---|
| Specification | Define identity, time, disagreement, requirements, recorded work and the meaning of a design selection. | [§§1–12](Attedra_Specification.md) and [§13](Design_Options.md). Section 13 takes precedence where it changes a rule. |
| Reference implementation | Apply those rules to structured records. Preserve exact references, resolve a read, compare positions and audit recorded history. | [Python library](reference/attedra_ref/), [native store](conformance/NATIVE.md) and [chained assertions](conformance/CHAINS.md). |
| Applications and agents | Determine who can see or change the record. Translate questions into bounded reads, show evidence, propose alternatives and obtain decisions. | [North Quay](examples/coordination.py), [coordination assistant](conformance/AGENT.md) and optional proposal host. |
| Evaluation | Check observable behavior against specified examples, regression cases, independent probes and archive replays. | [Fixture contract](conformance/README.md), [option cases](conformance/OPTIONS.md), [independent review](conformance/review/README.md) and [results](CONFORMANCE.md). |

PostgreSQL, the Python APIs, the chain evaluator, the assistant's tool names and its review workflow are implementation choices. A change to an extraction model or the way an agent searches for evidence can be evaluated separately from a change to the public rules.

## Follow a statement through the system

### 1. Identify the source

The application resolves the project, identities, issuance context, effective time and access rights. Each Assertion has the key `(item, context, source, option)`. The option is `null` on base. A property selector identifies a particular part of that Assertion. The context can identify an issue or a meeting. The reference design model uses integer ticks and explicit ordering for events whose relative order is known.

An exact reference answers *what was submitted?* A dated read answers *what applies here?* A correction can change the latter while leaving the original submission available for inspection. A dated read can therefore change after a backfill. Reproducing what a database contained before the backfill requires a preserved version of that database or archive.

### 2. Choose the question

A frame states the scope, cutoff, design, perspective and any applicable interpretation. At North Quay, the answer to “What detail applies to Door 105?” depends on the question being asked.

| Read | What it includes |
|---|---|
| `base` | Issued positions. The door schedule still points to the old detail immediately after the decision. |
| `preview` | The selected alternatives on base. A comparison can show what would change without committing a decision. |
| `directed` | Base with outstanding requirements in force. The approved detail can appear here before the schedule is revised. |
| `option` | The named option and applicable inherited work on the directed design. |
| `governing` | Decisions, obligations and evidence of capture alongside the issued record. This is the place to ask what remains. |

A participant perspective can narrow the view to distributed information. Delivery alone cannot establish that a person read a document. The host must enforce access independently, including access to any shared sources a query can reach.

### 3. Compare positions and keep their origins

The [design reader](reference/attedra_ref/design.py) resolves the applicable positions. The [chain evaluator](reference/attedra_ref/chains.py) can follow declared links and rules to compare statements that originate on different Items. At Door 105, one route leads through the schedule to a detail. A second leads through the room and its classification to a specification. The report exposes the sources and intervening links so another reader can check the disagreement.

One source can supply a value without providing enough evidence for a comparison. Inspect the requested properties, number of comparable pairs, exclusions, gaps and unresolved alternatives before concluding that sources agree. Literal comparison is the default. The application supplies any named, versioned interpretation.

### 4. Record a decision and check for completion

A directive records the reviewed basis, the selected design and each required change. A later issue by the responsible source can capture a requirement. The evidence has to match the subject, property, value and timing rules. If one decision shares only the seal requirement on a row that also specifies a finish, its support names that property. Two projects can support the same outstanding requirement and withdraw their decisions independently.

Conflicts, changes and expectation properties have histories. [Maintenance](conformance/MAINTENANCE.md) uses reverse dependencies and checkpoints to revisit affected work. Broad changes can still require full replay. A cache can be rebuilt from the account. An audit compares recorded histories with reconstruction.

## Storage and recovery

Choose the entry point that matches the records. The two PostgreSQL profiles use separate schemas.

| Entry point | Use | Contract |
|---|---|---|
| [`api.Session`](reference/attedra_ref/api.py) | Base fixtures and the legacy triple wire form | [`schema.sql`](reference/schema.sql) and [read shapes](conformance/README.md) |
| [`Design`](reference/attedra_ref/design.py) | Small in-memory histories, option studies and offline examples | [Worked options](conformance/OPTIONS.md) and [format adapter](reference/attedra_ref/adapter.py) |
| [`NativeSession`](reference/attedra_ref/native.py) | Persistent quad identities, typed and wire admission, decision history and replay | [`quad_schema.sql`](reference/quad_schema.sql), [`maintenance.sql`](reference/maintenance.sql) and [native setup](conformance/NATIVE.md) |

A fresh native session can read the latest direct work for one project from its checkpoint. The writer builds those frames and the reader checks the admission head, dependency metadata, version and digest. Earlier cuts and missing or stale data use replay. The full audit compares the cached work with a reconstruction. The project may still depend on account-wide base evidence.

Keep a separate account for each independent trust boundary. Projects that share a source library or obligations must be checked together in the same account. A project identifier alone grants no access.

For an upgrade, retain the original reader, database, trusted archive and any application ledger. Restore to an empty schema or rehearse the upgrade on a separate copy. Check exact selectors, histories and outstanding work at matching cutoffs. Follow the [checkpoint version 7 and rollback procedure](conformance/MAINTENANCE.md#verification-failure-and-rollback). A matching digest verifies bytes. Authority and authenticity depend on how the host obtained and protected them.

## How an agent uses the record today

The offline assistant uses a bounded question planner. An external model can use the [same evidence tools](conformance/AGENT.md#a-model-can-ask-for-evidence) through an authorized host. The model can choose how to investigate.

| Need | Tool |
|---|---|
| Establish scope and get findings and a work handle | `report` |
| Retrieve project work from that handle | `inspect` with `part="work"` |
| Follow a finding to its supporting route and original records | `inspect`, `evidence` |
| Find missing inputs or resolve a term against the project vocabulary | `gaps`, `candidates` |
| Compare designs or test the consequences of a proposed change | `compare`, `simulate` |

A host creates a separate task for the authorized principal and project. Temporary tool handles belong to that task. For a handoff, preserve exact record references and the frame needed to interpret them. The next task obtains its own authorization and resolves the evidence again.

A simulation is a private study. The [optional proposal host](conformance/AGENT.md#from-a-study-to-an-accountable-proposal) binds human review to an exact proposal and task. A separately authorized issuance can record the proposal on an option line under its own source. Adoption and the responsible document's later issue remain distinct acts.

## What a reconstruction application still needs

The [roadmap](ROADMAP.md) proposes a way for many workers to investigate a large archive without sharing a conversation. These are design requirements for future application work.

- **Original evidence** keeps the artifact edition, location within it, digest and source identity. Retain conflicting versions and distinguish the time something happened from the time it was discovered.
- **Extracted claims and inferences** identify their author or process, version, cited evidence and dependencies. A reviewer should be able to confirm one claim directly, mark another as inferred and reject a third without losing the rest. An agent's summary cannot independently corroborate its own source.
- **Questions and reviews** have durable identities, links to affected Items and exact selectors, and a history of decisions. A worker should be able to resume a relevant inquiry, find a competing explanation or reopen a conclusion when a cited issue changes.
- **Parallel processing** needs bounded tasks, safe retries, reconciliation of overlapping work and permission checks on each read and write. Measure whether a fresh worker can recover the right evidence from a limited view. Large-archive throughput and multi-worker convergence remain open tests.

The public contract should grow when independent applications need the same meaning to exchange a record. Search strategies, prompts, model selection and organization-specific guidance can evolve in the applications that use it.
