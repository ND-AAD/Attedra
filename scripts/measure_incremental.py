#!/usr/bin/env python3
"""Compare two isolated maintenance modes after each North Quay edit.

Run with a disposable ATTEDRA_DSN or via run_conformance.sh --measure-incremental.
The clock includes the write transaction and commit. Connections and checks
are outside the timed region. A new connection does not clear PostgreSQL caches.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
import os
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "reference"), str(ROOT / "examples")]
from attedra_ref.design import Quad, Selector  # noqa: E402
from attedra_ref.native import NativeSession  # noqa: E402
from attedra_ref.native_codec import digest  # noqa: E402
from attedra_ref.scratch import scratch_store  # noqa: E402
from coordination import item, populate  # noqa: E402

MODES = {"incremental": True, "full": False}
BACKFILL = Quad("detail-B", "backfilled-study", "A-501", None)
SHARED = Quad("detail-B", "shared-revision", "A-501", None)


def workload(unrelated, ticks):
    def create(s):
        with s.batch():
            populate(s, "revised")
            for i in range(unrelated):
                s.state(
                    Quad(f"other-{i}", "parallel", "unrelated", None), 2, {"note": i}
                )
            # In the long case each additional tick changes an actual carried
            # comparison, so the retained prefix includes both open and closed work.
            for t in range(10, ticks + 1):
                detail = "detail-A" if t % 2 == 0 else "detail-B"
                s.state(
                    Quad("door-101", f"prior-{t}", "A-601", None),
                    t,
                    {"detail": item(detail)},
                )

    yield "initial_batch", ticks, create
    yield (
        "detached",
        ticks + 1,
        lambda s: s.state(
            Quad("detached", "append", "other", None), ticks + 1, {"note": "standalone"}
        ),
    )
    yield (
        "local_link",
        ticks + 2,
        lambda s: s.state(
            Quad("door-107", "local-revision", "A-601", None),
            ticks + 2,
            {"detail": item("detail-B")},
        ),
    )
    yield (
        "shared_detail",
        ticks + 3,
        lambda s: s.state(SHARED, ticks + 3, {"acoustic_seal": False}),
    )
    yield "backfill", 4, lambda s: s.state(BACKFILL, 4, {"acoustic_seal": False})
    yield (
        "retime",
        ticks + 4,
        lambda s: s.correct(
            Quad("retime", "correction", "record-office", None),
            ticks + 4,
            BACKFILL,
            effective=7,
        ),
    )
    yield (
        "withdrawal",
        ticks + 5,
        lambda s: s.withdraw(
            Quad("retraction", "withdraw", "A-501", None),
            ticks + 5,
            Selector(SHARED, "acoustic_seal"),
        ),
    )


def write(dsn, mode, edit):
    with psycopg.connect(dsn) as connection:
        session = NativeSession(connection, incremental=MODES[mode])
        start = perf_counter()
        edit(session)
        elapsed = (perf_counter() - start) * 1000
        stats = deepcopy(session.last_maintenance)
        if not isinstance(stats, dict):
            raise RuntimeError(f"{mode} did not supply a maintenance report")
        return dict(write_ms=elapsed, maintenance=stats)


def check(dsn, mode, operation):
    # Reopen after commit. This lookup cannot see a writer's uncommitted cache.
    with psycopg.connect(dsn) as connection:
        session = NativeSession(connection, incremental=MODES[mode])
        history = session.recorded_history("P")
        if not history["direct"] or not history["chains"]:
            raise RuntimeError(f"{mode} {operation} lost a period inventory")
        audit = session.audit()
        if any(audit.values()):
            raise RuntimeError(f"{mode} {operation} failed audit: {audit!r}")
        return history


def once(dsn, unrelated, ticks, iteration):
    with ExitStack() as hosts:
        databases = {
            mode: hosts.enter_context(scratch_store(dsn, native=True)) for mode in MODES
        }
        rows = []
        previous = None
        for i, (name, tick, edit) in enumerate(workload(unrelated, ticks)):
            # Alternate which path runs first. Each operates on the same inputs
            # and each schema accumulates its own sequence of real commits.
            order = list(MODES)
            if (i + iteration) % 2:
                order.reverse()
            runs = {mode: write(databases[mode], mode, edit) for mode in order}
            copies = {mode: check(databases[mode], mode, name) for mode in MODES}
            history = copies["full"]
            checksum = digest(history)
            if history != copies["incremental"] or checksum != digest(
                copies["incremental"]
            ):
                raise RuntimeError(
                    f"history divergence after {name}, rows={unrelated}, ticks={ticks}"
                )
            if name == "detached" and previous != checksum:
                raise RuntimeError("the standalone note changed project periods")
            if name != "detached" and previous == checksum:
                raise RuntimeError(f"{name} failed to exercise a historical change")
            previous = checksum
            rows.append(
                dict(
                    operation=name,
                    tick=tick,
                    history_sha256=checksum,
                    audits_passed=True,
                    direct_intervals=len(history["direct"]),
                    chain_intervals=len(history["chains"]),
                    open_base_chains=sum(
                        p["kind"] == "chain"
                        and p["address"] == ("base", None)
                        and p["end"] is None
                        for p in history["chains"]
                    ),
                    **runs,
                )
            )
        return rows


def measure(dsn, unrelated, ticks, repeat):
    samples = [once(dsn, unrelated, ticks, i) for i in range(repeat)]
    writes = []
    for group in zip(*samples, strict=True):
        row = deepcopy(group[0])
        if len({sample["history_sha256"] for sample in group}) != 1:
            raise RuntimeError(f"non-repeatable history at {row['operation']}")
        for mode in MODES:
            durations = [sample[mode]["write_ms"] for sample in group]
            row[mode]["write_ms"] = round(median(durations), 3)
            if repeat > 1:
                row[mode]["samples_ms"] = [round(v, 3) for v in durations]
                # Timed substeps in last_maintenance can vary between samples.
                row[mode]["maintenance_samples"] = [
                    sample[mode]["maintenance"] for sample in group
                ]
        fast = row["incremental"]["write_ms"]
        row["full_over_incremental"] = (
            round(row["full"]["write_ms"] / fast, 3) if fast else None
        )
        writes.append(row)
    return dict(unrelated=unrelated, initial_ticks=ticks, writes=writes)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--sizes", nargs="+", type=int, help="unrelated rows in short histories"
    )
    ap.add_argument(
        "--long-ticks", type=int, help="length of extra history, 0 omits it"
    )
    ap.add_argument(
        "--repeat", type=int, default=1, help="fresh pairs of schemas per case"
    )
    ap.add_argument(
        "--quick", action="store_true", help="default to 0 unrelated rows and 12 ticks"
    )
    args = ap.parse_args()
    sizes = (
        args.sizes
        if args.sizes is not None
        else ([0] if args.quick else [0, 100, 1000])
    )
    ticks = (
        args.long_ticks if args.long_ticks is not None else (12 if args.quick else 32)
    )
    if min(sizes) < 0 or args.repeat < 1 or (ticks and ticks < 10):
        ap.error(
            "Use nonnegative sizes, positive repeats and either 0 or at least 10 long ticks."
        )
    dsn = os.environ.get("ATTEDRA_DSN")
    if not dsn:
        ap.error("Set ATTEDRA_DSN to a disposable PostgreSQL database.")
    with psycopg.connect(dsn) as conn:
        postgres = conn.info.server_version
    cases = [(n, 9) for n in sizes]
    if ticks:
        cases.append((0, ticks))
    output = dict(
        profile="North Quay revised",
        python=platform.python_version(),
        postgres_version=postgres,
        psycopg=psycopg.__version__,
        repeat=args.repeat,
        timing="Median milliseconds from write entry through commit on a fresh connection. "
        "Excludes connecting, separate cold history checks and both audits.",
        edits="Tick 4 backfill is later corrected to tick 7. Withdrawal targets the shared revision.",
        rows=[measure(dsn, n, t, args.repeat) for n, t in cases],
    )
    print(json.dumps(output, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
