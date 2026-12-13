"""Command-line interface for GuardWrap."""

from __future__ import annotations

import argparse
from typing import Sequence

from guardwrap import get_metrics, reset_state
from guardwrap.dashboard import run_demo_scenario, serve_dashboard


def _print_stats() -> None:
    m = get_metrics()
    print("=== GuardWrap Telemetry ===")
    print(f"Store backend : {m['store_backend']}")
    print(f"Leaked data   : {m['pii_blocked']} blocked {m['pii_by_type']}")
    print(f"Saved tokens  : {m['saved_tokens']} ({m['cache_hits']} cache hits)")
    print(
        f"Used tokens   : {m['used_tokens']} "
        f"(prompt={m['prompt_tokens']}, completion={m['completion_tokens']})"
    )
    print(f"Cost spent    : ${m['spend_usd']:.4f} USD")
    print(f"Cost saved    : ${m['money_saved_usd']:.4f} USD")
    print(f"Fallbacks     : {m['fallbacks_used']}")
    print(f"Budget kills  : {m['blocked_by_budget']}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="guardwrap",
        description="GuardWrap CLI for telemetry, demos, and the web dashboard.",
    )
    sub = parser.add_subparsers(dest="command")

    dash = sub.add_parser("dashboard", help="Launch the local web dashboard.")
    dash.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    dash.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    dash.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")

    sub.add_parser("stats", help="Print current telemetry metrics.")
    sub.add_parser("demo", help="Run a quick local @shield demo and print stats.")

    rst = sub.add_parser("reset", help="Reset stored metrics.")
    rst.add_argument("--cache", action="store_true", help="Also clear semantic cache.")

    args = parser.parse_args(argv)
    if args.command in (None, "dashboard"):
        host = getattr(args, "host", "127.0.0.1")
        port = getattr(args, "port", 8765)
        no_browser = getattr(args, "no_browser", False)
        serve_dashboard(host=host, port=port, open_browser=not no_browser)
        return 0
    if args.command == "stats":
        _print_stats()
        return 0
    if args.command == "demo":
        print(run_demo_scenario())
        _print_stats()
        return 0
    if args.command == "reset":
        reset_state(clear_cache=args.cache)
        print("GuardWrap telemetry reset.")
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
