#!/usr/bin/env python3
"""Local questions or JSON-lines function server for the coordination example."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Local checkout paths must precede imports of the example and reference packages.
sys.path[:0] = [str(ROOT / "reference"), str(ROOT)]

from attedra_ref.agent import CoordinationAgent  # noqa: E402
from attedra_ref.agent_drafts import ReviewInbox  # noqa: E402
from attedra_ref.agent_protocol import ensure, failure  # noqa: E402
from attedra_ref.errors import WriteError  # noqa: E402
from attedra_ref.values import parse_json_text, to_json_text  # noqa: E402
from examples.coordination import LABELS, QUESTIONS, STAGES, build  # noqa: E402


def open_stage(stage):
    return CoordinationAgent(build(stage), project="P", at=STAGES[stage], labels=LABELS)


def serve(agent):
    """One host session over newline-delimited JSON. This is not MCP."""
    for line in sys.stdin:
        call_id = None
        try:
            ensure(len(line) <= 65536)
            request = parse_json_text(line)
            ensure(isinstance(request, dict) and set(request) == {"id", "method", "params"})
            key = request["id"]
            ensure(type(key) in (str, int) and len(str(key)) <= 128)
            call_id = key
            method, params = request["method"], request["params"]
            ensure(isinstance(params, dict))
            if method == "session":
                ensure(not params)
                result = agent.menu()
            elif method == "tools/list":
                ensure(not params)
                result = agent.tools()
            elif method == "tools/call":
                ensure(set(params) == {"name", "arguments"})
                result = agent.call(params["name"], params["arguments"])
            elif method == "turn/start":
                ensure(not params)
                agent.begin_turn()
                result = agent.menu()
            else:
                result = failure("unsupported")
        except (WriteError, ValueError, TypeError, RecursionError):
            result = failure("invalid_input")
        print(to_json_text({"id": call_id, "result": result}), flush=True)


def show(result, raw=False):
    if raw:
        print(to_json_text(result))
        return
    # Data from statements may contain terminal control characters.
    print("".join(c if c.isprintable() else " " for c in result["answer"]))
    if result.get("data", {}).get("review"):
        print("Review digest", result["data"]["review"]["digest"])


def interactive(agent, stage, raw):
    print("Attedra · North Quay Arts Centre · local evidence only")
    print("Type :help for questions, :sources for exact evidence, :stage NAME or :quit.")
    result = {}
    while True:
        try:
            question = input(f"{stage} > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if question in (":quit", ":exit", "quit", "exit"):
            return
        if question == ":help":
            print("Stages", " · ".join(STAGES))
            print(*QUESTIONS, "Which option should we recommend?", "Prepare Option B for review",
                  sep="\n")
        elif question.startswith(":stage "):
            name = question[7:].strip()
            if name in STAGES:
                agent, stage, result = open_stage(name), name, {}
            else:
                print("Choose a stage from", ", ".join(STAGES))
        elif question == ":sources":
            print(to_json_text(result.get("citations", [])))
        elif question == ":data":
            print(to_json_text(result))
        elif question:
            result = agent.ask(question)
            show(result, raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="*")
    parser.add_argument("--stage", choices=list(STAGES), default="options")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--interactive", action="store_true")
    modes.add_argument("--stdio", action="store_true", help="serve local JSON-lines tool requests")
    parser.add_argument("--json", action="store_true", help="return the full evidence envelope")
    parser.add_argument("--inbox", metavar="SQLITE", help="save a review package in a local human inbox")
    parser.add_argument("--request-key", help="stable unique key for retrying the same handoff")
    args = parser.parse_args(argv)
    if (args.interactive or args.stdio) and args.question:
        parser.error("Pass a question in one-shot mode only.")
    if bool(args.inbox) != bool(args.request_key) or args.inbox and not args.question:
        parser.error("Specify both --inbox and --request-key with a one-shot draft question.")
    agent = open_stage(args.stage)
    if args.stdio:
        serve(agent)
    elif args.interactive or not args.question:
        interactive(agent, args.stage, args.json)
    else:
        response = agent.ask(" ".join(args.question))
        if args.inbox:
            data = response.get("data", {})
            review = data.get("review") or data.get("simulation", {}).get("review")
            if not review:
                parser.error("No complete review package is available for this question.")
            try:
                receipt = ReviewInbox(args.inbox).handoff(agent, args.request_key,
                                                          review["handle"], review["digest"])
            except WriteError as exc:
                parser.error(failure(exc.code)["error"]["message"])
            response["receipt"] = receipt
            response["answer"] += " Saved to the local review inbox. Receipt " + receipt
        show(response, args.json)


if __name__ == "__main__":
    main()
