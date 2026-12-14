# Attedra

Attedra is an open data model that follows the changes and conflicts in what several sources assert about the same things, and from those assertions builds the record of a project. It is meant for any work in which several parties make claims about the same items on their own schedules and often disagree. Its examples come from building design and construction, where drawings, schedules, specifications, meeting minutes and submittals describe the same doors, rooms and equipment on different clocks.

Attedra preserves the source of every assertion. Every statement has four coordinates.
- **what** is described (the Item)
- **when** it applies (the context)
- **who** says so (the source)
- **which design** it describes (the option, or null for base).

From that structure the model derives what changed, who disagrees, what was required, what has been fulfilled, what was withdrawn and what was reviewed. Most importantly, it derives **what still remains to be done**.

> **Attedra 0.3.1 · 14 December 2026.** This reliability patch corrects how the reference tracks outstanding work, checks issuer bindings and protects evidence during removal. It also tightens the base Session’s [compact ID rules](conformance/README.md#4-references-in-results-and-steps). The [common rules](Attedra_Specification.md) and [§13 Design options](Design_Options.md) remain at 0.2.0. See the [changes](CHANGELOG.md), [verification and known limits](CONFORMANCE.md) and [account upgrade guidance](CONFORMANCE.md#what-to-do-with-an-earlier-account).

## Try the coordination study

Open the [North Quay walkthrough](examples/north-quay.html) locally or run these commands from the project root with Python 3.12. The study uses synthetic data and runs offline.

```sh
python3 -B scripts/coordination_agent.py --stage options "Which option should we recommend?"
python3 -B scripts/coordination_agent.py --stage partial "Which approved changes have yet to appear in issued documents?"
python3 -B scripts/coordination_agent.py --interactive
```

[Inspect the chain](conformance/CHAINS.md) · [Read the agent contract](conformance/AGENT.md) · [Use the native store and rehearse recovery](conformance/NATIVE.md) · [Understand scaling](SCALING.md)

## What changes with a design option

A drawing shows a door without a seal. A designer proposes a seal on Tuesday. On Thursday the minutes direct A-501 to issue it. On Friday A-501 revises the drawing. On Thursday a **base** read still shows the original door, the **directed** design shows the required seal, and the **governing** read reports that A-501 owes a revision. Capture occurs on Friday and cites the actual drawing issue.

[Run the option example](conformance/OPTIONS.md) or start with [the worked directive](Design_Options.md#139-example-directive-and-capture). The reference implementation uses integer event ticks, with explicit ordering where known. The legacy store stays separate.

## The model in one page

The model has three primitives:
- **Items**: anything you can talk about, such as a door, a document, a milestone, a party or a story.
- **Connections**: untyped, ordered pairs of Items, such as "Room 12 contains Door 101". They carry lifecycle only.
- **Assertions**: what a source says about an Item at a context, keyed by the quad `(item, context, source, option)`.

Its main commitments:
- **Disagreement is data.** Two sources differing at one moment is a *conflict*. One source differing from its own earlier position is a *change*. Two requirements for different values are also a conflict. Comparing two assertions is one operation.
- **The record never ranks its authors.** When sources disagree, every position is kept and the disagreement is reported. A review records a decision; it does not make a value true. Only aligned evidence, the end of one side, or a correction showing there was never a disagreement ends a conflict.
- **Requirements are assertions too.** An *expectation* describes a future state of the same Item, in an expectation context. Evidence fulfills it; a withdrawal ends it.
- **Every unit of work is a story with a recorded beginning and, once resolved, an end.** Conflicts, changes and each property of an expectation are units of work. Open means it has begun and has no end. Stories nest: a directive that resolves a change creates a requirement inside that change's story. Reading what remains is therefore a lookup, not a recomputation.
- **What ends a story is a declared policy.** The specification's endings are the baseline. An application may declare its own, named and versioned, but a policy never changes the facts the model derives.
- **Nothing is overwritten.** Revisions are new assertions. Withdrawals, corrections, reviews and reconciliations are recorded acts. Permanent removal exists only for misrecorded entries that nothing depends on.

Start with [§1.5, “A story, end to end”](Attedra_Specification.md) for the base model. Section 13 extends its identity, work and evaluation rules.

## Quickest path to a worked example

§1.5 of the specification follows Door 101 through two issues of a door schedule:
1. A change from paint to stain is detected.
2. The owner directs lacquer, which creates a requirement.
3. A later issue showing lacquer fulfils it.

The conformance suite includes this example in executable form:
- `T13_01_section_1_5_walkthrough_day_by_day` replays it day by day.
- `T18_18_what_remains_on_the_section_1_5_example_at_each_rows_cutoff` reads "what remains" at the end of each day.

```bash
bash scripts/run_conformance.sh section_1_5
```

Each fixture is a readable JSON file in `conformance/fixtures/`, made of steps (writes) and reads with their expected results. [`examples/README.md`](examples/README.md) maps every worked example in §12 of the specification to its fixtures.

## Running the reference checks

Run these checks from a source checkout with Docker and [uv](https://docs.astral.sh/uv/). uv provides Python 3.12 and psycopg 3.3.6 on demand. The disposable database helper reads [schema.sql](reference/schema.sql) and [quad_schema.sql](reference/quad_schema.sql) from the checkout. The Python wheel contains the library only.

```bash
bash scripts/run_conformance.sh
```

**What the script does:**
- It starts a disposable PostgreSQL 18.6 container, pinned by image digest.
- It runs the model, adapter, harness and storage checks, then runs each base fixture in its own temporary schema.
- It writes `conformance/results.json`, including the environment and a SHA-256 of the package contents.
- It exits non-zero on failure, error, blocked fixtures or a filter matching nothing.
- After every fixture, it also checks that the recorded beginnings and endings equal what the rules derive (9.5.8, invariant I-17).

**Options:**
- Set `ATTEDRA_PG_PORT` to use a port other than 55432.
- Pass fixture-name fragments to run a subset. Subsets write `conformance/results.subset.json` so the full evidence is preserved.
- A full run also checks the [independent suite](conformance/review/README.md) before running the base fixtures. Use `bash scripts/run_conformance.sh --review` to run only that suite without replacing results. The [current independent results](conformance/review.results.json) are separate from the original five-build comparison.

[`CONFORMANCE.md`](CONFORMANCE.md) records the results for this release, with the exact environment and package hash.

## What is in this repository

| Path | Contents |
|---|---|
| `Attedra_Specification.md` | The common rules of the 0.2.0 specification. |
| `Design_Options.md` | Normative §13 including the decision grammar and cases O01–O54. |
| `conformance/OPTIONS.md` | Executable examples, test map and limitations of the option model. |
| `conformance/README.md` | The fixture contract: step and read formats, result shapes, matching, error codes. |
| `conformance/fixtures/` | 427 fixtures in 18 families (T01–T18), each keyed to the rules it exercises. |
| `conformance/run.py` | The runner. |
| `reference/schema.sql` | Three tables for the base Session and its legacy triple interface. |
| `reference/quad_schema.sql` | Native identity and format checks for a separate empty schema. |
| `reference/attedra_ref/` | The reference library, Python 3.12 over PostgreSQL. The base Session, the wire adapter and the design decision model have separate entry points. |
| `scripts/` | `run_conformance.sh` runs the checks; `measure_locality.py` and `measure_scale.py` are the measurements reported in `CONFORMANCE.md`. |
| `examples/` | A guide from the specification's worked examples to the fixtures. |
| `CONFORMANCE.md`, `CHANGELOG.md`, `LICENSE`, `NOTICE` | Evidence, history, license and copyright notice. |

Use `attedra_ref.api.Session` with the base schema only. It uses the 0.1.0 wire form for base records. Use [`attedra_ref.adapter` and `attedra_ref.design`](conformance/OPTIONS.md) for version conversion and option traces. Do not point the base Session at the native storage contract.

```python
import psycopg
from attedra_ref.api import Session

with psycopg.connect("postgresql://…") as conn:      # a database holding reference/schema.sql
    s = Session(conn)
    s.create_item("door-101", "door")
    # … create the source and context Items, then write Assertions:
    s.assert_("door-101", "arch-100cd", "a-601", '{"finish": "stain"}')
    s.read("what_remains", {"frame": {"scope": "project"}})
```

Read names, arguments and result shapes are in `conformance/README.md` §5.

## Supported limits

- **Performance.** The specification makes no performance guarantee (§11.4). The scale and locality figures in `CONFORMANCE.md` describe the 0.1.0 base implementation. The option model recomputes its small event histories.
- **Known limitations** are declared in §11.7. They cover moving records between implementations that lack an application's comparison rules, literal comparison named on a single requirement, recorded frames, and a few rare normalization cases.
- **Not provided by the model** (§11.3): identity registries, authorization and roles, notifications, read receipts, unit and equivalence registries, and replay of the store as it was at a past recording time.
- **Comparison rules are the application's.** Attedra compares literally unless an application declares a named, versioned interpretation. An interpretation might treat `1/8"` and `.125"` as equal, read `3'0"` as `3'-0"`, absorb common misspellings, or equate "90 min" with "1.5 h".
  - The rules, and the logic behind them, belong to the program.
  - The model records which interpretation applies and from when. A project-wide normalization takes effect when it is made, closes the disagreements it resolves, and is cited wherever it makes two values match (7.3.8).
  - The reference ships only small fixture interpretations used by the tests.

## Roadmap

The native profile now keeps [persistent dependency indexes and resumable history](conformance/MAINTENANCE.md) within an account. Broad changes can still require full replay. Further work includes wider temporal coverage, costs on highly connected projects and independent history checks. Read [the limits](conformance/NATIVE.md) before evaluating a deployment.

Shared obligations, identity continuity after replacement and application ending policies in participant perspectives remain deferred under §11.2.

## License

Apache License 2.0. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).

Copyright 2026 Nick Duch.
