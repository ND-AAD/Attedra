#!/usr/bin/env python3
"""Synthetic chain scaling cases. Emit JSON to stdout, no external services."""

from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reference"))
from attedra_ref.chains import ChainEngine, compare_chains  # noqa: E402
from attedra_ref.design import Design, Quad  # noqa: E402


def carry(direction):
    return {
        "@carry": {
            "scope": {"@ref": "item", "id": "P"},
            "along": "link",
            "toward": direction,
            "pairs": [["measure", "measure", "equal"]],
        }
    }


def ref(name):
    return {"@ref": "item", "id": name}


def topology(n):
    """One shared assembly reaches n receivers. A local switch affects one."""
    model = Design()
    members = {"first", "second", "hub"}
    model.state(Quad("mapping", "a", "notes", None), 1, {"carry": carry("referrer")})
    for i, source in enumerate(("first", "second")):
        model.state(Quad(source, "a", "catalog", None), 1, {"measure": i})
    model.state(Quad("hub", "a", "plan", None), 1, {"link": ref("first")})
    for i in range(n):
        item = f"unit-{i}"
        members.add(item)
        model.state(
            Quad(item, "a", "schedule", None), 1, {"link": ref("hub"), "measure": 2}
        )
        local = f"local-{i}"
        members.add(local)
        model.state(Quad(local, "a", "typical", None), 1, {"measure": 3})
        model.state(Quad(item, "a", "local-plan", None), 1, {"link": ref(local)})
    # Record both changes as later issues. The second changes all remaining units.
    model.state(Quad("unit-0", "b", "local-plan", None), 2, {"link": None})
    model.state(Quad("hub", "b", "plan", None), 3, {"link": ref("second")})
    return (
        [model.read(i) for i in range(1, 4)],
        members,
        [f"unit-{i}" for i in range(n)],
    )


def dense(n):
    model = Design()
    model.state(Quad("mapping", "a", "notes", None), 1, {"carry": carry("referrer")})
    model.state(Quad("receiver", "a", "plan", None), 1, {"link": ref("origin")})
    for i in range(n):
        model.state(Quad("origin", "a", f"issuer-{i}", None), 1, {"measure": i})
    return [model.read(1)], {"receiver"}, ["receiver"]


def diamonds(n):
    model = Design()
    members = {"s0"}
    model.state(Quad("mapping", "a", "notes", None), 1, {"carry": carry("referent")})
    model.state(Quad("s0", "a", "catalog", None), 1, {"measure": 1})
    for i in range(n):
        left, right, join = f"L{i}", f"R{i}", f"s{i + 1}"
        members.update([left, right, join])
        model.state(
            Quad(f"s{i}", "a", "plan", None), 1, {"link": [ref(left), ref(right)]}
        )
        for side in (left, right):
            model.state(Quad(side, "a", "plan", None), 1, {"link": ref(join)})
    model.state(Quad(join, "a", "schedule", None), 1, {"measure": 2})
    return [model.read(1)], members, [join]


def fan_out(n):
    model = Design()
    model.state(Quad("mapping", "a", "notes", None), 1, {"carry": carry("referrer")})
    model.state(Quad("first", "a", "catalog", None), 1, {"measure": 1})
    model.state(Quad("second", "a", "spec", None), 1, {"measure": 2})
    targets = [f"unit-{i}" for i in range(n)]
    for name in targets:
        model.state(
            Quad(name, "a", "plan", None), 1, {"link": [ref("first"), ref("second")]}
        )
    return [model.read(1)], set(targets), targets


def run_case(dataset, labels, repeat):
    images, members, items = dataset
    timings = {label: [] for label in labels}
    delta_times = {label: [] for label in labels}
    result = {}
    for _ in range(repeat):
        engine = None
        prior = None
        for label, rows in zip(labels, images, strict=True):
            start = perf_counter()
            if engine is None:
                engine = ChainEngine(rows, scopes={"P": members})
            else:
                engine.update(rows)
            ready = perf_counter()
            delta = engine.delta("measure", items) if prior is not None else None
            measured = perf_counter()
            report = engine.chain_report("measure", items)
            read = perf_counter()
            payload = json.dumps(
                report, separators=(",", ":"), ensure_ascii=False
            ).encode()
            done = perf_counter()
            timings[label].append(
                [1000 * (ready - start), 1000 * (read - measured), 1000 * (done - read)]
            )
            if label != "initial" and len(images) > 1:
                cold = ChainEngine(rows, scopes={"P": members}).chain_report(
                    "measure", items
                )
                if cold != report:
                    raise RuntimeError("incremental and fresh results differ")
                expected = compare_chains(prior, cold)
                for bucket in (
                    "introduced",
                    "cleared",
                    "changed",
                    "ambiguous",
                    "limitations",
                ):
                    if delta[bucket] != expected[bucket]:
                        raise RuntimeError("focused delta differs in " + bucket)
                changes = [r for r in expected["persisting"] if r["support_changed"]]
                if changes != [r for r in delta["persisting"] if r["support_changed"]]:
                    raise RuntimeError("focused delta missed support changes")
            prior = report
            result[label] = {
                **engine.stats,
                "bytes": len(payload),
                "proof_hops": sum(len(f["support"]) for f in report["findings"]),
                "comparisons": report["coverage"]["comparisons"],
                "executions": report["coverage"]["evaluations"],
                "groups": len(report["groups"]),
                "findings": len(report["findings"]),
            }
            if delta is not None:
                delta_times[label].append(1000 * (measured - ready))
                result[label].update(
                    delta_mode=delta["mode"],
                    delta_places=delta["examined_places"],
                    delta_comparisons=delta["comparisons"],
                    delta_bytes=len(json.dumps(delta, separators=(",", ":")).encode()),
                )
    for label, times in timings.items():
        for key, values in zip(
            ("build_or_update_ms", "report_ms", "encode_ms"), zip(*times), strict=True
        ):
            result[label][key] = round(median(values), 3)
        if delta_times[label]:
            result[label]["delta_ms"] = round(median(delta_times[label]), 3)
    return result


def measure(size=100, fan_in=12, depth=12, repeat=3):
    results = {
        "python": platform.python_version(),
        "platform": platform.system(),
        "arch": platform.machine(),
        "parameters": dict(size=size, fan_in=fan_in, depth=depth, repeat=repeat),
    }
    results.update(
        run_case(topology(size), ["initial", "local_edit", "shared_edit"], repeat)
    )
    results.update(run_case(dense(fan_in), ["fan_in"], repeat))
    results.update(run_case(fan_out(size), ["fan_out"], repeat))
    results.update(run_case(diamonds(depth), ["diamonds"], repeat))
    results["diamonds"]["number_of_routes"] = 2**depth
    for label, key, expected in [
        ("fan_in", "findings", fan_in * (fan_in - 1) // 2),
        ("fan_out", "findings", size),
        ("fan_out", "executions", 1),
        ("fan_out", "groups", 1),
        ("diamonds", "findings", 1),
        ("diamonds", "proof_hops", 4 * depth),
        ("local_edit", "closure_edges_examined", 0),
        ("shared_edit", "closure_edges_examined", size + 1),
        ("local_edit", "delta_places", 1),
        ("shared_edit", "delta_places", size),
    ]:
        if results[label][key] != expected:
            raise RuntimeError(
                f"{label}: expected {key}={expected}, got {results[label][key]}"
            )
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--size", type=int, default=100)
    p.add_argument("--fan-in", type=int, default=12)
    p.add_argument("--depth", type=int, default=12)
    p.add_argument("--repeat", type=int, default=3)
    args = p.parse_args()
    if min(vars(args).values()) < 1:
        p.error("sizes and repetitions must be positive")
    print(json.dumps(measure(**vars(args)), indent=2))


if __name__ == "__main__":
    main()
