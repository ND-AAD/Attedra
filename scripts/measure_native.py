"""Cost of replay vs indexed reads. Use run_conformance.sh --measure-native."""

import argparse
import json
import os
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

import psycopg
from attedra_ref.design import Quad
from attedra_ref.native import NativeSession
from attedra_ref.scratch import scratch_store

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from coordination import DIRECTIVE, populate  # noqa: E402


def measured(fn, repeats):
    samples = []
    for _ in range(repeats):
        t = perf_counter()
        result = fn()
        samples.append((perf_counter() - t) * 1000)
    return result, round(median(samples), 3)


def run(count, repeats):
    with (
        scratch_store(os.environ["ATTEDRA_DSN"], native=True) as dsn,
        psycopg.connect(dsn) as conn,
    ):
        s = NativeSession(conn)

        def create():
            with s.batch():
                populate(s, "revised")
                for i in range(count):
                    s.state(
                        Quad("other-" + str(i), "parallel", "unrelated", None),
                        2,
                        {"note": i},
                    )

        _, write = measured(create, 1)
        point, exact = measured(lambda: s.record(DIRECTIVE), repeats)
        history, lookup = measured(lambda: s.recorded_history("P"), repeats)
        design, replay = measured(s.snapshot, repeats)
        audit, verify = measured(s.audit, 1)
        if (
            any(audit.values())
            or len(point["values"]["@targets"]) != 2
            or len(design.outstanding(6, "P")) != 2
            or len(history["chains"]) < 3
        ):
            raise RuntimeError("incorrect history")
        total, volume = conn.execute("""SELECT count(*),sum(pg_column_size(a))
                                    FROM assertions AS a""").fetchone()
        return dict(
            unrelated=count,
            assertions=total,
            row_bytes=volume,
            batch_ms=write,
            exact_ms=exact,
            recorded_ms=lookup,
            snapshot_ms=replay,
            audit_ms=verify,
            chain_intervals=len(history["chains"]),
            direct_intervals=len(history["direct"]),
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", nargs="+", type=int, default=[0, 100, 1000])
    ap.add_argument("--repeat", type=int, default=5)
    args = ap.parse_args()
    print(
        json.dumps(
            dict(repeat=args.repeat, rows=[run(n, args.repeat) for n in args.sizes]),
            indent=2,
        )
    )
