from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lateflag.engine import Engine, PolicyError
from lateflag.fixture import FixtureError, load_fixture
from lateflag.model import POLICIES
from lateflag.report import format_run


DEMO_CASES = (
    ("fixtures/01-disconnected-duplicate.json", "unrestricted"),
    ("fixtures/02-shared-authority.json", "unrestricted"),
    ("fixtures/03-assigned-gate.json", "assigned-gate"),
    ("fixtures/04-strict-online-unreachable.json", "strict-online"),
    ("fixtures/05-same-scanner-repeat.json", "unrestricted"),
    ("fixtures/06-reconnect-still-disconnected.json", "unrestricted"),
    ("fixtures/07-strict-online-reconnect.json", "strict-online"),
    ("fixtures/08-reconnect-after-authority.json", "unrestricted"),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lateflag",
        description=(
            "Apply one admission policy to a fixture, print admit or refuse "
            "and the reason, then sync scanner journals and print conflicts."
        ),
    )
    parser.add_argument(
        "target",
        help="fixture JSON path, or 'demo' to run the published fixtures",
    )
    parser.add_argument(
        "--policy",
        choices=POLICIES,
        help="admission policy; required unless target is demo",
    )
    args = parser.parse_args(argv)

    root = Path.cwd()
    try:
        if args.target == "demo":
            if args.policy is not None:
                raise PolicyError("demo already applies one policy per fixture; omit --policy")
            chunks = []
            for relative, policy in DEMO_CASES:
                chunks.append(run_one(root / relative, relative, policy).rstrip("\n"))
            sys.stdout.write("\n\n".join(chunks) + "\n")
            return 0
        if args.policy is None:
            raise PolicyError("pass --policy unrestricted, assigned-gate, or strict-online")
        path = Path(args.target)
        display = args.target
        sys.stdout.write(run_one(path, display, args.policy))
        return 0
    except (FixtureError, PolicyError, OSError) as exc:
        sys.stderr.write(f"lateflag: {exc}\n")
        return 2


def run_one(path: Path, display: str, policy: str) -> str:
    fixture = load_fixture(path)
    engine = Engine(fixture, policy)
    decisions = engine.apply()
    recorded = engine.recorded_admissions()
    conflicts = engine.sync()
    include_assignment_note = policy == "assigned-gate" and bool(conflicts)
    return format_run(
        policy=policy,
        fixture_path=display,
        decisions=decisions,
        conflicts=conflicts,
        recorded_count=len(recorded),
        include_assignment_note=include_assignment_note,
        steps=engine.steps,
    )
