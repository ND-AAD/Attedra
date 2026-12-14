"""Print the 11 draft observations as JSON. Exit 1 on differences, 2 on incomplete coverage."""

import json
import sys

import probe_chains
import probe_options


def encode(value):
    # JSON booleans must stay distinct from integer 0 and 1.
    return json.dumps(value, allow_nan=False, sort_keys=True, ensure_ascii=False)


def run():
    cases = {}
    for probe in (probe_options, probe_chains):
        for name, expected, observed in probe.results():
            if name in cases:
                raise ValueError(f"duplicate case {name}")
            match = encode(expected) == encode(observed)
            cases[name] = {
                "status": "MATCH" if match else "GAP",
                "expected": expected,
                "observed": observed,
            }
    required = {f"O{i}" for i in range(55, 60)} | {f"D{i:02}" for i in range(1, 7)}
    if cases.keys() != required:
        raise ValueError(f"unexpected case inventory {sorted(required ^ cases.keys())}")
    gaps = [name for name, case in cases.items() if case["status"] == "GAP"]
    print(
        json.dumps(
            {"matches": len(cases) - len(gaps), "gaps": gaps, "cases": cases},
            allow_nan=False,
            ensure_ascii=False,
            indent=2,
        )
    )
    return int(bool(gaps))


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Exception as error:
        print(
            f"Incomplete draft comparison ({type(error).__name__}): {error}",
            file=sys.stderr,
        )
        sys.exit(2)
