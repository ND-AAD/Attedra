"""Small draft comparisons. Run with PYTHONPATH=reference and Python 3.12."""

import json

from attedra_ref import adapter, chain_history, native_wire
from attedra_ref.chains import ChainEngine
from attedra_ref.design import Quad
from attedra_ref.errors import WriteError
from attedra_ref.native import Account


def item(name):
    return {"@ref": "item", "id": name}


def key(subject, source, issue="first"):
    return Quad(subject, issue, source, None)


def bakery(*, same_source=False, duration=45, minimum=False, cycle=False):
    """The timer on the oven disagrees with the baking time in a recipe."""
    account = Account()

    def state(subject, source, values):
        account.apply("state", (key(subject, source), 1, values), {})

    for subject in ("oven", "recipe"):
        account.apply(
            "connection", (key(subject, "register"), 1, "bakery", subject), {}
        )
    state("oven", "book" if same_source else "timer", {"duration": duration})
    required = {"amount": 1, "unit": "h"} if minimum else 60
    state("recipe", "book", {"duration": required})
    if cycle:
        state("oven", "plan", {"uses": [item("recipe"), item("recipe")]})
        state("recipe", "plan", {"uses": item("oven")})
    else:
        state("oven", "plan", {"uses": item("recipe")})
    rule = {
        "@carry": {
            "scope": item("bakery"),
            "along": "uses",
            "toward": "referrer",
            "pairs": [["duration", "duration", "at_least" if minimum else "equal"]],
        }
    }
    return account, {"instruction": rule}


def with_rule(**options):
    account, values = bakery(**options)
    account.apply("state", (key("method", "policy"), 1, values), {})
    return account.design


def trace(design, *, ordered=False, at=2):
    frame = {"scope": "bakery", "cutoff": at, "design": {"mode": "base"}}
    if ordered:
        frame.update(interpretation="duration-minutes", interpretation_version="1")
    rows = design.read(at, "base", project="bakery")
    return ChainEngine(rows, frame=frame).chain_trace("oven", "duration")


def ordered_outcome(design, at):
    outcomes = []
    for row in trace(design, ordered=True, at=at)["comparisons"]:
        comparison = row["comparison"]
        outcomes.append(
            {
                name: comparison[name]
                for name in ("kind", "difference", "limitation", "code")
                if name in comparison
            }
        )
    return outcomes


def results():
    # §§5.1, 6.1, 8.1. Two different grounds, one communication.
    findings = trace(with_rule(same_source=True))["findings"]
    yield (
        "D01",
        [{"kind": "conflict", "family": ["oven", "duration", "book", "book"]}],
        [{"kind": row["kind"], "family": row["family"]} for row in findings],
    )

    # §11.1. Submit the same unversioned wire input to both entry points.
    # This compares admission paths. Archive restoration is a separate operation.
    account, values = bakery()
    wire = dict(key("method", "policy")._asdict(), values=values)
    converted = adapter.from_native(wire)
    saved = native_wire.insert(account, wire, at=1)
    yield (
        "D02",
        {"adapter": "0.2.0", "stored": "0.2.0", "findings": 0},
        {
            "adapter": converted["origin_format"],
            "stored": account.rows[saved][0],
            "findings": len(trace(account.design)["findings"]),
        },
    )

    # §§8.2–8.3. Select the family from its actual recorded base period.
    design = with_rule()
    (period,) = chain_history.periods(design, "bakery", mode="base")
    try:
        ref = design.review(key("oven", "reviewer"), 2, "bakery", period["unit"])
    except WriteError as error:
        review = error.code
    else:
        basis = design.exact(ref).data["basis"]
        review = (
            "exact" if basis == period["changes"][-1]["findings"] else "different_basis"
        )
    yield "D03", "exact", review

    # §6.3. A new heading alone cannot change the first issue's 45 minutes.
    design = with_rule(minimum=True)
    design.state(key("timer", "timer"), 1, {"duration_unit": "min"})
    design.state(key("timer", "timer", "second"), 2, {"duration_unit": "h"})
    below = [{"kind": "below", "difference": -15}]
    yield (
        "D04",
        {"first": below, "second": below},
        {
            "first": ordered_outcome(design, 1),
            "second": ordered_outcome(design, 2),
        },
    )

    # §6.4. Length in millimetres cannot be normalized into time.
    design = with_rule(minimum=True, duration={"amount": 45, "unit": "mm"})
    yield (
        "D05",
        [{"kind": "limited", "limitation": "not_comparable"}],
        ordered_outcome(design, 2),
    )

    # §§5.3–5.5. Preserve both link indices and the back edge in one proof.
    findings = trace(with_rule(cycle=True))["findings"]
    yield (
        "D06",
        [{"kind": "conflict", "distance": 1, "indices": [0, 1], "back_edges": 1}],
        [
            {
                "kind": row["kind"],
                "distance": row["distance"],
                "indices": sorted(
                    h["index"] for h in row["support"] if h["receiver"] == "oven"
                ),
                "back_edges": sum(h["receiver"] == "recipe" for h in row["support"]),
            }
            for row in findings
        ],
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
