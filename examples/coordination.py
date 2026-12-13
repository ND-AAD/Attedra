"""North Quay Arts Centre. Synthetic coordination record, no building-code advice.

Use build() for a single historical cut or populate() inside NativeSession.batch().
Ticks are effective instants in this example, not statement or insertion order.
"""

from attedra_ref.design import Design, Quad

STAGES = dict(issued=3, options=5, directed=6, partial=7, captured=8, revised=9)
ROOMS = {101: 8, 102: 9, 103: 10, 104: 11, 105: 12, 106: 13, 107: 14, 108: 15}
LABELS = {
    "P": "North Quay Arts Centre",
    "A-101": "Level 1 plan",
    "A-601": "Door schedule",
    "A-501": "Jamb and threshold details",
    "AC-1": "Acoustic zoning",
    "A-001": "General notes",
    "H-1": "Hardware schedule",
    "ID-2": "Finishes register",
    "spec-08": "Openings specification",
    "minutes": "Coordination minutes 06",
    "seal-A": "Option A",
    "seal-B": "Option B",
    "detail-A": "Detail A",
    "detail-B": "Detail B",
    "detail-C": "Detail C",
    "stc-35": "Studio partition",
    "transfer": "Transfer air",
    "architect": "Architect",
    "HW-4": "Sealed set",
    "HW-2": "Standard set",
    "seals": "Door seal options",
    **{f"door-{n}": f"Door {n}" for n in ROOMS},
    **{f"room-{r}": f"Room {r}" for r in ROOMS.values()},
}
DIRECTIVE = Quad("P", "minutes-06", "minutes", None)
QUESTIONS = (
    "Which doors fail acoustic requirements?",
    "What happens if we change Detail A?",
    "Which conflicts disappear under Option B?",
    "What new conflicts does Option B introduce?",
    "Which approved changes have yet to appear in issued documents?",
    "What did the architect know when the decision was made?",
)


def item(name):
    return {"@ref": "item", "id": name}


def carry(along, source, target):
    return {
        "carry": {
            "@carry": {
                "scope": item("P"),
                "along": along,
                "toward": "referrer",
                "pairs": [[source, target, "equal"]],
            }
        }
    }


def populate(d, stage="issued"):
    until = STAGES[stage]
    seen = set()

    def issue(sheet, context, at, audience=("architect", "owner")):
        ref = Quad(sheet, context, sheet, None)
        if ref not in seen:
            d.issue(ref, at, audience)
            seen.add(ref)
        return ref

    def state(name, sheet, context, at, properties, option=None):
        if option is None:
            issue(
                sheet,
                context,
                at,
                ("owner",) if sheet == "ID-2" else ("architect", "owner"),
            )
        d.state(Quad(name, context, sheet, option), at, properties)

    issue("register", "scope-01", 1)
    issue("A-101", "plan-issue-1", 1)
    for n, r in ROOMS.items():
        door, room = f"door-{n}", f"room-{r}"
        for obj in (door, room):
            d.connection(Quad(obj, "scope-01", "register", None), 1, "P", obj)
        studio = n in {101, 103, 105, 108}
        detail = "detail-A" if n in (105, 106) else "detail-B" if studio else "detail-C"
        state(door, "A-101", "plan-issue-1", 1, {"room": item(room)})
        state(
            door,
            "A-601",
            "schedule-issue-1",
            2,
            {"detail": item(detail), "finish": "paint"},
        )
        state(
            door,
            "H-1",
            "hardware-issue-1",
            2,
            {"hardware_set": item("HW-4" if detail == "detail-B" else "HW-2")},
        )
        state(
            room,
            "AC-1",
            "acoustic-issue-1",
            2,
            {"acoustic_class": item("stc-35" if studio else "transfer")},
        )
    for name in "ABC":
        state("detail-" + name, "A-501", "issue-01", 1, {"acoustic_seal": name == "B"})
    for cls in ("stc-35", "transfer"):
        state(
            cls, "spec-08", "spec-issue-1", 1, {"door_acoustic_seal": cls == "stc-35"}
        )
    state(
        "rule-detail",
        "A-001",
        "notes-issue-1",
        1,
        carry("detail", "acoustic_seal", "acoustic_seal"),
    )
    state(
        "rule-class",
        "spec-08",
        "spec-issue-1",
        1,
        carry("acoustic_class", "door_acoustic_seal", "door_acoustic_seal"),
    )
    state(
        "rule-room",
        "spec-08",
        "spec-issue-1",
        1,
        carry("room", "door_acoustic_seal", "acoustic_seal"),
    )
    state("door-102", "ID-2", "finish-issue-1", 3, {"finish": "veneer"})
    if until < 4:
        return d
    issue("minutes", "workshop", 4)
    for name in ("seal-A", "seal-B"):
        d.declare(Quad(name, "workshop", "minutes", None), 4, "P", "seals")
    for sheet, context in (
        ("A-501", "study-a"),
        ("A-601", "study-b"),
        ("H-1", "study-b"),
    ):
        issue(sheet, context, 5)
    state("detail-A", "A-501", "study-a", 5, {"acoustic_seal": True}, "seal-A")
    state("door-105", "A-601", "study-b", 5, {"detail": item("detail-B")}, "seal-B")
    state("door-105", "H-1", "study-b", 5, {"hardware_set": item("HW-4")}, "seal-B")
    if until >= 6:
        issue("minutes", "minutes-06", 6)
        d.direct(DIRECTIVE, 6, "seal-B", requires=d.difference("seal-B", 5))
    if until >= 7:
        d.distribute(
            Quad("ID-2", "transmittal-7", "clerk", None),
            7,
            Quad("ID-2", "finish-issue-1", "ID-2", None),
            ("architect",),
        )
        state("door-105", "H-1", "hardware-issue-2", 7, {"hardware_set": item("HW-4")})
    if until >= 8:
        state("door-105", "A-601", "schedule-issue-2", 8, {"detail": item("detail-B")})
    if until >= 9:
        state(
            "room-14", "AC-1", "acoustic-issue-2", 9, {"acoustic_class": item("stc-35")}
        )
    return d


def build(stage="issued"):
    return populate(Design(maintain=False), stage)
