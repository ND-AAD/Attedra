"""Run the independent review against one selected source tree. No result files are overwritten."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import tomllib
import unittest


HERE = Path(__file__).resolve().parent


class ReviewResult(unittest.TextTestResult):
    """Count methods once while retaining every failing subtest in the normal traceback."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.statuses = {}

    def addSuccess(self, test):
        super().addSuccess(test)
        self.statuses[test.id()] = "pass"

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.statuses[test.id()] = "fail"

    def addError(self, test, err):
        super().addError(test, err)
        self.statuses[test.id()] = "error"

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.statuses[test.id()] = "skip"

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err:
            if issubclass(err[0], test.failureException):
                self.statuses.setdefault(test.id(), "fail")
            else:
                self.statuses[test.id()] = "error"


def fingerprint(root, paths):
    h = hashlib.sha256()
    for path in sorted(paths):
        h.update(path.relative_to(root).as_posix().encode() + b"\0")
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=HERE.parents[1],
        help="root of a trusted 0.2 or 0.3 checkout to import and test",
    )
    parser.add_argument("--offline", action="store_true", help="omit database tests")
    parser.add_argument("--json", action="store_true", help="emit per-method JSON on stdout")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    root = args.source.resolve()
    ref = root / "reference"
    if not (ref / "attedra_ref/design.py").is_file():
        parser.error("source must contain reference/attedra_ref/design.py")
    version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    if not version.startswith(("0.2.", "0.3.")):
        parser.error(f"unsupported source profile {version}")
    # Select the target before importing any helpers, including the example build.
    sys.path[:0] = [str(ref), str(root), str(HERE)]
    env = {"python": platform.python_version()}
    if args.offline:
        os.environ.pop("ATTEDRA_DSN", None)
    elif dsn := os.environ.get("ATTEDRA_DSN"):
        import psycopg

        with psycopg.connect(dsn) as db:
            env.update(
                psycopg=psycopg.__version__,
                postgresql=db.execute("SHOW server_version").fetchone()[0],
            )
    else:
        parser.error("use bash scripts/run_conformance.sh --review or select --offline")
    modules = ["test_review_base", "test_review_decisions"]
    if version.startswith("0.3."):
        modules.extend(("test_review_chains", "test_review_coordination"))
        if not args.offline:
            modules.append("test_review_native")
    files = [*ref.rglob("*.py"), *ref.rglob("*.sql"), root / "pyproject.toml"]
    if version.startswith("0.3."):
        files.extend([root / "examples/coordination.py", root / "conformance/test_agent.py"])
    source_hash = fingerprint(root, files)
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    if not suite.countTestCases():
        parser.error("no tests selected")
    result = unittest.TextTestRunner(
        resultclass=ReviewResult, verbosity=2 if args.verbose else 1
    ).run(suite)
    counts = Counter(result.statuses.values())
    if fingerprint(root, files) != source_hash:
        parser.error("source changed while running tests")
    print(f"{version} review by test method: {dict(counts)}", file=sys.stderr)
    if args.json:
        print(
            json.dumps(
                dict(
                    version=version,
                    environment=env,
                    offline=args.offline,
                    source_sha256=source_hash,
                    suite_sha256=fingerprint(HERE, HERE.glob("*.py")),
                    counts=counts,
                    tests=result.statuses,
                ),
                indent=2,
                sort_keys=True,
            )
        )
    return 0 if result.wasSuccessful() and len(result.statuses) == result.testsRun else 1


if __name__ == "__main__":
    sys.exit(main())
