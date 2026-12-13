"""Regenerate the offline North Quay case from the engine. No remote calls."""

from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "reference"), str(ROOT)]
from attedra_ref.agent import CoordinationAgent  # noqa: E402
from attedra_ref.chains import ChainEngine  # noqa: E402
from attedra_ref.design import Field  # noqa: E402
from examples.coordination import (  # noqa: E402
    DIRECTIVE,
    LABELS,
    QUESTIONS,
    ROOMS,
    STAGES,
    build,
)

VIEWS = [
    (
        "Issued",
        "issued",
        None,
        "The studio door has no seal.",
        "Two paths meet at Door 105. Follow the door schedule to its detail and the floor plan to the room specification.",
    ),
    (
        "Option A",
        "options",
        "seal-A",
        "A shared detail moves the problem.",
        "Adding a seal to Detail A helps the studio. Door 106 uses the same detail and its room needs transfer air.",
    ),
    (
        "Option B",
        "options",
        "seal-B",
        "A targeted change protects both rooms.",
        "Use Detail B and hardware set HW-4 at Door 105. The adjacent transfer door keeps its original detail.",
    ),
    (
        "Decision",
        "directed",
        None,
        "The decision is ahead of the drawings.",
        "The owner directs Option B in the minutes. Two documents owe revisions. Compare the issued record with the directed design.",
    ),
    (
        "First issue",
        "partial",
        None,
        "Only the hardware is documented.",
        "H-1 now shows HW-4. The door schedule still sends the builder to Detail A.",
    ),
    (
        "Captured",
        "captured",
        None,
        "The schedule completes the decision.",
        "A-601 now points to Detail B. Both obligations are met. The separate finish conflict still needs review.",
    ),
    (
        "New brief",
        "revised",
        None,
        "A later change affects another door.",
        "The acoustic consultant reclassifies Room 14. Door 107 needs review. The completed decision about Door 105 stays on record.",
    ),
]


def view(d, tick, mode, option):
    rows = d.read(tick, mode, project="P", option=option)
    engine = ChainEngine(rows, frame={"scope": "P"})
    report = engine.chain_report()
    assert report["complete"] and not report["ambiguous"] and not report["gaps"]
    doors = []
    for n, room in ROOMS.items():
        name = f"door-{n}"
        result = engine.chain_trace(name, "acoustic_seal")
        (pair,) = result["comparisons"]
        values = {s["source"]: s["value"] for s in pair["sides"]}

        def selected(doc, prop):
            (pos,) = rows[Field(name, doc, prop)]
            return pos.value["id"]

        doors.append(
            dict(
                n=n,
                room=room,
                detail=LABELS[selected("A-601", "detail")],
                hardware=selected("H-1", "hardware_set"),
                seal=values["A-501"],
                needed=values["spec-08"],
                basis=pair["basis"],
                distance=pair["distance"],
                issues=[r["property"] for r in report["findings"] if r["item"] == name],
            )
        )
    return doors


def case():
    data = []
    for label, stage, option, title, note in VIEWS:
        d = build(stage)
        t = STAGES[stage]
        modes = (
            ["option"] if option else ["base", "directed"] if 6 <= t <= 7 else ["base"]
        )
        agent = CoordinationAgent(d, project="P", at=t, labels=LABELS)
        questions = (
            [QUESTIONS[0]]
            if t == 3
            else list(QUESTIONS[1:4]) + ["Which option should we recommend?"]
            if t == 5
            else list(QUESTIONS[4:])
        )
        qa = [(q, agent.ask(q)["answer"]) for q in questions]
        duties = []
        if t >= 6:
            for need, state, sources in d.adoption(DIRECTIVE, t)["duties"]:
                duties.append(
                    dict(
                        sheet=need.field.source,
                        prop=need.field.prop,
                        value=need.proposed.value["id"],
                        state=state,
                        issue=sorted(s.ref.context for s in sources),
                    )
                )
        data.append(
            dict(
                label=label,
                tick=t,
                title=title,
                note=note,
                qa=qa,
                duties=duties,
                designs={m: view(d, t, m, option) for m in modes},
            )
        )
    return data


if __name__ == "__main__":
    path = ROOT / "examples" / "north-quay.html"
    markup = path.read_text()
    payload = json.dumps(case(), ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    output, n = re.subn(
        r'(<script type="application/json" id="record">).*?(</script>)',
        lambda m: m[1] + payload + m[2],
        markup,
        flags=re.S,
    )
    if n != 1:
        raise ValueError("missing data anchor")
    path.write_text(output)
