"""Command-line entry point."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .analysis import run_live, run_offline
from .config import SEASON_EXAMPLE, load_settings
from .contracts import STATES
from .errors import ConfigError, ProviderError, PulseError
from .exports import verify_bundle, write_bundle
from .provider import build_chain, build_llm, build_summary_chain
from .registry import load_registry
from .research import build_research_llm, run_research


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="main.py", description="Sankranthi Pulse")
    p.add_argument("--all", action="store_true", help="analyse all five states")
    p.add_argument("--state", help="analyse a single state")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="rule-based, no API call")
    mode.add_argument("--live", action="store_true", help="use Gemini (needs an API key)")
    p.add_argument("--research", action="store_true",
                   help="use Gemini + Google Search to propose CANDIDATE evidence (needs a key)")
    p.add_argument("--verify", nargs="?", const=str(SEASON_EXAMPLE), metavar="DIR",
                   help="verify a bundle directory (default: packaged offline example)")
    p.add_argument("--resume", metavar="PATH", help="state-checkpoint directory from a live run")
    p.add_argument("--out", default="output", help="parent directory for new bundles")
    p.add_argument("--bundle-dir", help="write the bundle to exactly this directory")
    return p


def resolve_state(name: str) -> str:
    for s in STATES:
        if s.lower() == name.strip().lower():
            return s
    raise ConfigError(f"Unknown state {name!r}. Choose from: {', '.join(STATES)}")


def _verify(directory: Path) -> int:
    problems = verify_bundle(directory)
    if problems:
        print(f"FAILED verification of {directory}:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"OK: {directory} passed verification (consistency only, not factual truth).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.verify is not None:
        return _verify(Path(args.verify))
    if args.all == bool(args.state):
        parser.error("choose exactly one of --all or --state NAME")
    if not (args.offline or args.live or args.research):
        parser.error("choose --offline, --live or --research")
    checkpoint_dir: Path | None = None
    try:
        states = STATES if args.all else [resolve_state(args.state)]
        snapshot, records = load_registry()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        mode = "research" if args.research else ("live" if args.live else "offline")
        bundle = Path(args.bundle_dir) if args.bundle_dir else Path(args.out) / f"{stamp}-{mode}"
        if args.research:
            settings = load_settings()
            result = run_research(states, snapshot, settings.model,
                                  build_research_llm(settings, build_llm(settings)))
            bundle.mkdir(parents=True, exist_ok=True)
            out_file = bundle / "candidates.json"
            out_file.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"Candidates: {len(result['records'])} kept, {result['dropped_unmatched']} "
                  f"dropped (no grounded source). Review before use: {out_file}")
            return 0
        if args.offline:
            report = run_offline(states, snapshot, records)
        else:
            settings = load_settings()
            resume = Path(args.resume) if args.resume else None
            if resume is not None and not resume.is_dir():
                raise ConfigError(f"--resume path is not a directory: {resume}")
            checkpoint_dir = bundle / "states"
            llm = build_llm(settings)
            report = run_live(states, snapshot, records, build_chain(settings, llm),
                              build_summary_chain(settings, llm), settings.model,
                              checkpoint_dir, resume)
        write_bundle(report, bundle)
    except ProviderError as exc:
        print(f"error: {exc}", file=sys.stderr)
        if checkpoint_dir is not None:
            print(f"State checkpoints: {checkpoint_dir}")
            print(f"Resume with: python main.py --all --live --resume {checkpoint_dir}")
        return 2
    except PulseError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Bundle directory: {bundle}")
    if checkpoint_dir is not None:
        print(f"State checkpoints: {checkpoint_dir}")
    print(f"Verify with: python main.py --verify {bundle}")
    return 0
