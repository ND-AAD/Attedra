# Attedra roadmap

[Overview](README.md) · [Architecture](ARCHITECTURE.md) · [Changelog](CHANGELOG.md) · [Verification](CONFORMANCE.md)

**The test for Attedra is whether the next reader can pick up the work.** Imagine replacing a schedule editor halfway through a design change. With the permitted project record and the published interface, can a new application tell which document still owes a revision, why, and what would count as completion?

The milestones below describe a proposed order for the repository. The [specification](Attedra_Specification.md) and [design options](Design_Options.md) are versioned independently. A milestone for an application, experiment or implementation does not automatically change the standard.

## 0.3.4.dev1 · Reference development build

A reader can start with a structured history, compare issued and proposed designs, trace a disagreement through linked sources and check which requirements have been captured. This build adds review of carried findings, preserves issue-specific unit evidence and implements the pair-state and hand-over decisions in the draft. The [North Quay example](examples/north-quay.html) and [verification report](CONFORMANCE.md) describe the tested behavior.

Remaining work includes wider coverage of participant histories, interpreted comparisons, late changes and the cost of replay on highly connected projects. The specification's [deferred questions in §11](Attedra_Specification.md) remain open. A passing reference suite alone cannot establish interoperability.

## Specification 0.3.0 · Proposed review

The [six amendments](specification/0.3.0-draft/README.md) and [chained assertions](specification/0.3.0-draft/Chained_Assertions.md) are ready for independent evaluation. The [eleven selected observations](specification/0.3.0-draft/Comparison.md) now agree with the draft. Test the same examples with a second reader built from the rules alone before claiming interoperability.

## 0.4.0 · Historical ingestion and iterative reconstruction

The next deliverable is a small, public, synthetic archive that another developer can ingest and audit offline. Start with one design decision, two schedules, meeting minutes and contradictory accounts of what was issued.

1. **Inventory the originals.** Keep artifact identities, fingerprints, editions, locations and provenance. Include identical copies, a backup, `FINAL`, `FINAL_V2` and `final_final_v4`. A filename is a lead. The issue record determines what was issued.
2. **Reconstruct in passes.** Separate file discovery, extraction, identity matching and review. Preserve competing readings when the evidence is incomplete. Allow a reviewer to follow any extracted value back to the relevant sheet, passage or message.
3. **Distinguish evidence from interpretation.** Keep source statements, machine extractions, inferred links, human reviews and open questions identifiable in exports. Capture the author or process, version and support for each derived claim.
4. **Introduce late evidence.** Withhold a schedule, insert a plausible but mistaken summary, then deliver the schedule and a correction. Show which conclusions change, which remain supported and which questions reopen.
5. **Replay from a clean start.** Retry a batch, reverse arrival order and divide the archive between workers. Compare those results with a single reconstruction of the same material, preserving known event order and genuine uncertainty.

The milestone passes when a fresh reader can explain the decision, identify the outstanding document at each cutoff and cite the original evidence without access to the importing agent's conversation. Reprocessing an identical batch creates no duplicate duties. A correction to one detail leaves independently supported claims intact. Publish the inputs, expected answers, commands and observed failures together.

## Later milestones

| Target | Work | Test of progress |
|---|---|---|
| **0.5.0** | Geometry and spatial relationships in drawings and BIM | Trace a geometric observation to a particular model edition, object, units and coordinate frame. Distinguish a moved object from an identity change or an uncertain match. |
| **0.6.0** | Persistent investigations, evidence-linked agent memory and parallel ingestion | Give independent workers partial views and several plausible lines of inquiry. A fresh worker can resume the right question, challenge a prior conclusion and find the original evidence. Measure duplicate work, missed corrections and convergence across passes. |
| **0.7.0** | Entity resolution across documents | Follow a renamed door across a plan, schedule and submittal. Preserve competing identities and reverse an incorrect merge without losing any original citation. |
| **0.8.0** | Independent applications and permissioned collaboration | Switch applications during a partially completed change. Recover the authorized outstanding work without exposing a restricted document through a derived result. |
| **0.9.0** | Interoperability and external validation | Have an independent implementation exchange histories and reproduce specified answers. Publish disagreements, missing capabilities and the results of upgrade and recovery exercises. |
| **1.0.0** | Stable public contract | Publish versioned rules, compatibility expectations, migration guidance and repeatable conformance tests that independent implementers can use without relying on the Python implementation. |

## How to evaluate the agent boundary

Keep the evidence and expected outcomes fixed while varying the model, tools and guidance. Compare an agent reading source material directly with one using structured records and one using both. Give each the same permissions. Separate questions discovered independently from questions supplied by the evaluator.

- **Accuracy and attribution.** Score claims individually. Track unsupported details, missed contrary evidence, direct verification, inference and appropriate uncertainty.
- **Handoff and correction.** Start a new task with no shared conversation. Check whether it follows the relevant inquiry, returns to the source after a plausible partial answer and revisits only the conclusions affected by a correction.
- **Cost and scale.** Report documents opened, context used, elapsed time, storage, retries and work repeated across workers. Increase archive size and interconnection separately. Validate multi-terabyte operation before claiming it.
- **Guidance.** Compare minimal instructions with project, user and organization context. Include cases where a familiar convention is wrong. Record when extra guidance helps and when it anchors the agent to a mistaken answer.

Publish reproducible examples with the model or planner version, inputs, evaluation rules and limits. Keep confidential project records, credentials and private run logs outside public test data. Smaller reading budgets in a retrieval task cannot establish how much data a model needs for training.
