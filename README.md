# Attedra

Attedra is an open data model for keeping a project understandable as people, software and AI agents take turns working on it. It preserves what each source said, where sources disagree, what was decided and **what still needs to happen**.

A team approves a change to Door 105. The hardware schedule is revised. The door schedule still points to the old detail. A coordinator joining the project tomorrow should be able to find the outstanding revision, the decision behind it and the evidence that would close it. An agent starting with an empty conversation should be able to do the same.

[Architecture](ARCHITECTURE.md) · [Roadmap](ROADMAP.md) · [Specification](Attedra_Specification.md) · [Design options](Design_Options.md) · [Verification](CONFORMANCE.md)

**Reference development build 0.3.4.dev1 · 14 December 2026.** The seven previously failing [draft comparisons](specification/0.3.0-draft/Comparison.md) now match. Imported chain rules require [explicit format selection](conformance/NATIVE.md#rule-admission-and-replay). The published specification remains at 0.2.0 while [0.3.0](specification/0.3.0-draft/README.md) is under review. See the [changelog](CHANGELOG.md) and [upgrade and rollback instructions](conformance/MAINTENANCE.md#verification-failure-and-rollback) before trying an existing account.

## Follow one decision

Open the [North Quay walkthrough](examples/north-quay.html) locally or run the same question at three points in the [synthetic project](examples/coordination.py). The example runs offline from a source checkout with Python 3.12 or later. It needs no database, model or credentials.

```sh
for stage in directed partial captured; do
  python3 -B scripts/coordination_agent.py --stage "$stage" "Which approved changes have yet to appear in issued documents?"
done
```

| Point in the record | What the next reader can establish | Open revisions |
|---|---|---:|
| Decision recorded | The minutes (`minutes-06`) approve Option B. A-601 owes Detail B and H-1 owes the sealed hardware set. | 2 |
| Hardware issued | `hardware-issue-2` captures the hardware change. A-601 still owes Detail B. | 1 |
| Door schedule issued | `schedule-issue-2` captures the remaining change. Both issues can be traced back to the decision. | 0 |

The minutes establish the requirement. Each responsible document supplies its own evidence of completion. Rerun an earlier stage to reconstruct the answer at that point.

Try a second question about the issued design.

```sh
python3 -B scripts/coordination_agent.py --stage issued "Which conflicts are there over finish and acoustic seal?"
```

The assistant compares nine pairs. Two sources give different finishes for Door 102. At Door 105, the issued detail lacks the acoustic seal the room requires. [Follow the citations](conformance/CHAINS.md) to see how the detail and the room requirement both reach the same door. Run `python3 -B scripts/coordination_agent.py --interactive` to explore other stages.

## How the record works

An **Item** is something the project can refer to, such as a door, document or decision. A **Connection** is an ordered pair of Items with a history. An **Assertion** records a source's statement at four coordinates, called the **quad**.

| Coordinate | Question | Example |
|---|---|---|
| Item | What is described? | Door 105 |
| Context | On what occasion? | Second issue of the door schedule |
| Source | Which document or party says so? | A-601 |
| Option | Which design does this describe? | `null` for base, or a particular alternative |

A revised statement from one source can be a change. Two sources that disagree can open a conflict. A decision can create an expectation. Attedra records when each piece of work begins and why it ends. A reader can distinguish an issued value, a proposal, an outstanding instruction and a later correction.

Start with the [Door 101 story in §1.5](Attedra_Specification.md), the [worked directive in §13.9](Design_Options.md#139-example-directive-and-capture) or the [guide to executable examples](examples/README.md).

## Where to start building

| Goal | Starting point |
|---|---|
| Implement the model independently | [Common rules](Attedra_Specification.md), [normative §13](Design_Options.md), [fixture contract](conformance/README.md) and [test inputs](conformance/fixtures/) |
| Read a design or inspect a past decision | [Option examples](conformance/OPTIONS.md), [Python library](reference/attedra_ref/) and [native PostgreSQL guide](conformance/NATIVE.md) |
| Connect an agent | [Tool calls, evidence and proposal review](conformance/AGENT.md) and [offline CLI](scripts/coordination_agent.py) |
| Evaluate a deployment | [Verification and limits](CONFORMANCE.md), [scaling measurements](SCALING.md) and [maintenance](conformance/MAINTENANCE.md) |

The current assistant queries structured records. The host supplies identities, permissions, project scope and the records themselves. Historical file ingestion, geometric interpretation and persistent investigations are [planned application work](ROADMAP.md). The public example uses a bounded local planner. It makes no claim about live model performance or production-scale archives.

## Verify the reference implementation

Use a source checkout with Docker and [uv](https://docs.astral.sh/uv/). The Python wheel contains the library. The checkout also supplies the schemas, examples and fixtures.

```sh
bash scripts/run_conformance.sh
```

The script starts a disposable PostgreSQL 18.6 container on localhost. It runs the project tests, the [independent review](conformance/review/README.md) and the base fixtures, including transition audits and recovery checks. The [verification report](CONFORMANCE.md) gives the results, fingerprints, environment and outstanding limitations.

- Use `bash scripts/run_conformance.sh section_1_5` for the Door 101 fixtures. Filtered runs preserve the full reports.
- Use `bash scripts/run_conformance.sh --review` for the independent suite alone.
- Set `ATTEDRA_PG_PORT` to change the default port of 55432.

## An Attedra stack

Attedra is open source because anyone should be free to build on it. We are exploring an open interface for project software, much like a standard connector for hardware. Developers who have never met should be able to build compatible programs from a public specification and a shared set of tests.

A workspace could bring those programs together as different lenses on the same project. Teams should be free to choose a workspace, build their own or use the programs independently.

Architecture, engineering and construction are our starting point. In [North Quay](examples/north-quay.html), the hardware schedule reflects an approved change while the door schedule still needs a revision. The same problem can arise at a music festival. The organizers move a concert to a smaller hall and update the festival website, but the box office still offers the original number of seats.

One practical test would be to switch tools at that moment. Could an independently built schedule editor or ticketing system pick up where its predecessor left off? With only the published interface and the records it has permission to read, it should be able to show what still needs to change, who owes it and why.

## License

Apache License 2.0. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).

Copyright 2026 Nick Duch.
