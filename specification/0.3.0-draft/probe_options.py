"""Compare draft options cases against the reference without a database.

From the repository root run
    PYTHONPATH=reference python3.12 -B specification/0.3.0-draft/probe_options.py

Each GAP contributes to a nonzero exit, including differences on older releases.
"""

import json
from copy import deepcopy

from attedra_ref import native, native_wire
from attedra_ref.chains import as_ref
from attedra_ref.design import Design, Field, Quad, Selector
from attedra_ref.errors import WriteError


DECISION = Quad("P", "adopt", "owner", None)
PROPOSAL = Quad("door", "study", "sheet", "A")
FINISH = Field("door", "sheet", "finish")


def attempt(write, *args, **kwargs):
    try:
        write(*args, **kwargs)
    except WriteError as error:
        return error.code
    return "accepted"


def partial_target():
    """A requires both properties. B reuses only the seal of A's expectation."""
    account = native.Account()
    target = Quad("door", "demand", "sheet", None)
    both = {"seal": True, "finish": "oak"}
    for line, values in (("A", both), ("B", {"seal": True})):
        account.apply(
            "declare", (Quad(line, "declare", "owner", None), 0, "P", line), {}
        )
        account.apply("state", (PROPOSAL._replace(option=line), 1, values), {})
    native_wire.insert(
        account, dict(target._asdict(), values=both), 2, expectation=True
    )

    def directive(line, at, properties, target_prop=None):
        origins = [
            as_ref(Selector(PROPOSAL._replace(option=line), p)) for p in properties
        ]
        values = {
            "@action": "direct_option",
            "@project": native.item("P"),
            "@option": native.item(line),
            "@frame": {
                "scope": native.item("P"),
                "cutoff": at,
                "perspective": "record",
                "design": {"mode": "option", "project": "P", "option": line},
            },
            "@basis": origins,
            "@targets": [as_ref(Selector(target, target_prop))],
            "@requires": [
                {"from": origin, "expectation": as_ref(Selector(target, p))}
                for origin, p in zip(origins, properties, strict=True)
            ],
        }
        return dict(DECISION._replace(context=line)._asdict(), values=values)

    native_wire.insert(account, directive("A", 3, both), 3)
    whole = attempt(
        native_wire.insert, deepcopy(account), directive("B", 4, ["seal"]), 4
    )
    subset = attempt(
        native_wire.insert, account, directive("B", 4, ["seal"], "seal"), 4
    )

    def supports(at):
        units = account.design.outstanding(at, "P")
        return {
            p: sorted(q.context for q in units.get(Selector(target, p), ()))
            for p in both
        }

    before = supports(4)
    account.apply(
        "cancel",
        (DECISION._replace(context="undo"), 5, DECISION._replace(context="A")),
        {},
    )
    return {
        "whole": whole,
        "subset": subset,
        "supports": before,
        "after_cancel": supports(5),
    }


def option():
    design = Design()
    design.declare(Quad("A", "declare", "owner", None), 0, "P", "layout")
    return design


def prior_pair(active):
    """Backfill the base act only after admission, retaining its true issuer and tick."""
    d = option()
    if not active:
        d.connection(Quad("scope", "initial", "plan", None), 0, "P", "door")
    d.connection(Quad("scope", "study", "sheet", "A"), 1, "P", "door", active)
    d.direct(DECISION, 4, "A")
    d.connection(Quad("scope", "issue", "builder", None), 2, "P", "door", active)
    pair = Field("P", "door", edge=True)
    (base,) = d.read(4)[pair]
    ((_, duty, evidence),) = d.adoption(DECISION, 4)["duties"]
    return {
        "active_at_4": base.value,
        "drift": pair in d.drift(DECISION),
        "duty_at_4": duty,
        "outstanding": len(d.outstanding(4, "P")),
        "evidence": sorted([d.exact(o.ref).at, o.ref.source] for o in evidence),
    }


def final_element():
    d = option()
    d.state(Quad("door", "brief", "spec", None), 1, {"finish": "steel"})
    d.state(PROPOSAL, 2, {"finish": "oak"})
    d.declare(
        Quad("part", "select", "owner", None),
        3,
        "P",
        source="A",
        takes=[Selector(PROPOSAL, "finish")],
    )
    d.direct(DECISION, 4, "part")
    old, new = [p for p in d.history("P") if p["kind"] == "conflict"]
    return {
        "source": d.standing("A", 4),
        "ending": old["end"]["cause"],
        "at": [old["end"]["at"], new["begin"]["at"]],
        "owner": list(new["address"]),
        "related": [[*address, tick] for address, tick in new["related"]],
    }


def corrected_issue():
    d = option()
    d.state(PROPOSAL, 2, {"finish": "oak"})
    d.direct(DECISION, 4, "A")
    fresh = attempt(d.state, PROPOSAL._replace(context="new"), 5, {"finish": "oak"})
    fix = attempt(
        d.correct, Quad("door", "fix", "sheet", None), 6, PROPOSAL, effective=5
    )
    preview = []
    for tick in (4, 5):
        rows = d.read(tick, "preview", project="P", members=["A"])
        preview.append(rows[FINISH][0].value if FINISH in rows else None)
    ((need, duty, _),) = d.adoption(DECISION, 4)["duties"]
    return {
        "new_issue": fresh,
        "correction": fix,
        "preview_at_4_5": preview,
        "frozen_at_4": [need.proposed.at, need.proposed.value],
        "duty_at_4": duty,
        "drift": FINISH in d.drift(DECISION),
    }


def results():
    yield (
        "O55",
        {
            "whole": "incomplete_directive",
            "subset": "accepted",
            "after_cancel": {"seal": ["B"], "finish": []},
            "supports": {"seal": ["A", "B"], "finish": ["A"]},
        },
        partial_target(),
    )
    for case_id, active in (("O56", True), ("O57", False)):
        yield (
            case_id,
            {
                "active_at_4": active,
                "drift": True,
                "duty_at_4": "captured",
                "outstanding": 0,
                "evidence": [[2, "builder"]],
            },
            prior_pair(active),
        )
    yield (
        "O58",
        {
            "source": "resolved",
            "ending": "handed_over",
            "at": [4, 4],
            "owner": ["directed", "P"],
            "related": [["option", "A", 2]],
        },
        final_element(),
    )
    yield (
        "O59",
        {
            "new_issue": "line_closed",
            "correction": "accepted",
            "preview_at_4_5": [None, "oak"],
            "frozen_at_4": [2, "oak"],
            "duty_at_4": "outstanding",
            "drift": True,
        },
        corrected_issue(),
    )


if __name__ == "__main__":
    gaps = 0
    for case, expected, observed in results():
        status = "MATCH" if expected == observed else "GAP"
        print(
            case,
            status,
            "expected",
            json.dumps(expected, sort_keys=True),
            "observed",
            json.dumps(observed, sort_keys=True),
        )
        gaps += status == "GAP"
    raise SystemExit(int(gaps > 0))
