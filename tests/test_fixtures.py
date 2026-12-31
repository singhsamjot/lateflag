import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from lateflag.cli import DEMO_CASES, main, run_one
from lateflag.engine import Engine
from lateflag.fixture import FixtureError, load_fixture, parse_fixture
from lateflag.model import ReachabilityChange, Scan
from lateflag.report import FORBIDDEN_UNDO_PHRASES
from tests.expected import (
    DEMO,
    FIXTURE_01,
    FIXTURE_02,
    FIXTURE_03,
    FIXTURE_04,
    FIXTURE_05,
    FIXTURE_06,
    FIXTURE_07,
    FIXTURE_08,
)


ROOT = Path(__file__).resolve().parents[1]

CASES = (
    ("fixtures/01-disconnected-duplicate.json", "unrestricted", FIXTURE_01),
    ("fixtures/02-shared-authority.json", "unrestricted", FIXTURE_02),
    ("fixtures/03-assigned-gate.json", "assigned-gate", FIXTURE_03),
    ("fixtures/04-strict-online-unreachable.json", "strict-online", FIXTURE_04),
    ("fixtures/05-same-scanner-repeat.json", "unrestricted", FIXTURE_05),
    ("fixtures/06-reconnect-still-disconnected.json", "unrestricted", FIXTURE_06),
    ("fixtures/07-strict-online-reconnect.json", "strict-online", FIXTURE_07),
    ("fixtures/08-reconnect-after-authority.json", "unrestricted", FIXTURE_08),
)


def _base_fixture(**overrides: object) -> dict:
    raw = {
        "tickets": [{"id": "T"}],
        "gates": ["A", "B"],
        "scanners": [
            {"id": "door-a", "gate": "A", "authority_reachable": False},
            {"id": "door-b", "gate": "B", "authority_reachable": False},
        ],
        "scans": [{"scanner": "door-a", "ticket": "T"}],
    }
    raw.update(overrides)
    return raw


class FixtureResultTests(unittest.TestCase):
    def test_published_results_are_pinned(self) -> None:
        for relative, policy, expected in CASES:
            with self.subTest(fixture=relative):
                actual = run_one(ROOT / relative, relative, policy)
                self.assertEqual(actual, expected)

    def test_five_current_fixtures_keep_pinned_results(self) -> None:
        for relative, policy, expected in CASES[:5]:
            with self.subTest(fixture=relative):
                actual = run_one(ROOT / relative, relative, policy)
                self.assertEqual(actual, expected)

    def test_disconnected_duplicate_admits_both_and_flags_late(self) -> None:
        fixture = load_fixture(ROOT / "fixtures/01-disconnected-duplicate.json")
        engine = Engine(fixture, "unrestricted")
        decisions = engine.apply()
        self.assertEqual([item.outcome for item in decisions], ["admit", "admit"])
        conflicts = engine.sync()
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0].ticket, "T")
        self.assertEqual(conflicts[0].scanners, ["door-a", "door-b"])
        self.assertTrue(conflicts[0].happened)
        report = run_one(
            ROOT / "fixtures/01-disconnected-duplicate.json",
            "fixtures/01-disconnected-duplicate.json",
            "unrestricted",
        )
        self.assertIn("each admission already happened", report)
        for phrase in FORBIDDEN_UNDO_PHRASES:
            self.assertNotIn(phrase, report.lower())

    def test_shared_authority_refuses_the_second_scan(self) -> None:
        fixture = load_fixture(ROOT / "fixtures/02-shared-authority.json")
        engine = Engine(fixture, "unrestricted")
        decisions = engine.apply()
        self.assertEqual(decisions[0].outcome, "admit")
        self.assertEqual(decisions[1].outcome, "refuse")
        self.assertEqual(decisions[1].reason, "already admitted")
        self.assertEqual(engine.sync(), [])

    def test_assigned_gate_refuses_wrong_gate_and_still_conflicts_same_gate(self) -> None:
        fixture = load_fixture(ROOT / "fixtures/03-assigned-gate.json")
        engine = Engine(fixture, "assigned-gate")
        decisions = engine.apply()
        self.assertEqual(
            [(item.scanner, item.outcome, item.reason) for item in decisions],
            [
                ("door-b", "refuse", "wrong gate"),
                ("door-a1", "admit", "admitted from local journal"),
                ("door-a2", "admit", "admitted from local journal"),
            ],
        )
        conflicts = engine.sync()
        self.assertEqual(conflicts[0].scanners, ["door-a1", "door-a2"])
        report = run_one(
            ROOT / "fixtures/03-assigned-gate.json",
            "fixtures/03-assigned-gate.json",
            "assigned-gate",
        )
        self.assertIn(
            "assignment reduced cross-gate risk and did not make the admission unique",
            report,
        )

    def test_strict_online_refuses_when_authority_is_unreachable(self) -> None:
        fixture = load_fixture(ROOT / "fixtures/04-strict-online-unreachable.json")
        engine = Engine(fixture, "strict-online")
        decisions = engine.apply()
        self.assertEqual(decisions[0].outcome, "refuse")
        self.assertEqual(decisions[0].reason, "authority unreachable")
        self.assertEqual(engine.recorded_admissions(), [])
        self.assertEqual(engine.sync(), [])

    def test_one_scanner_refuses_its_own_repeat(self) -> None:
        fixture = load_fixture(ROOT / "fixtures/05-same-scanner-repeat.json")
        engine = Engine(fixture, "unrestricted")
        decisions = engine.apply()
        self.assertEqual(decisions[0].outcome, "admit")
        self.assertEqual(decisions[1].outcome, "refuse")
        self.assertEqual(decisions[1].reason, "already admitted on this scanner")
        self.assertEqual(len(engine.recorded_admissions()), 1)
        self.assertEqual(engine.sync(), [])

    def test_reconnect_uploads_and_leaves_the_other_scanner_disconnected(self) -> None:
        fixture = load_fixture(ROOT / "fixtures/06-reconnect-still-disconnected.json")
        self.assertIsInstance(fixture.scans[1], ReachabilityChange)
        engine = Engine(fixture, "unrestricted")
        decisions = engine.apply()
        self.assertEqual(
            [(item.scanner, item.outcome, item.reason) for item in decisions],
            [
                ("door-a", "admit", "admitted from local journal"),
                ("door-a", "refuse", "already admitted"),
                ("door-b", "admit", "admitted from local journal"),
            ],
        )
        self.assertEqual(engine.authority_admits["T"], "door-a")
        self.assertFalse(engine.scanners["door-b"].authority_reachable)
        self.assertEqual(decisions[0].outcome, "admit")
        conflicts = engine.sync()
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0].scanners, ["door-a", "door-b"])
        self.assertTrue(conflicts[0].happened)
        report = run_one(
            ROOT / "fixtures/06-reconnect-still-disconnected.json",
            "fixtures/06-reconnect-still-disconnected.json",
            "unrestricted",
        )
        self.assertIn("each admission already happened", report)
        for phrase in FORBIDDEN_UNDO_PHRASES:
            self.assertNotIn(phrase, report.lower())

    def test_both_offline_admits_then_reconnect_does_not_undo(self) -> None:
        fixture = parse_fixture(
            _base_fixture(
                scans=[
                    {"scanner": "door-a", "ticket": "T"},
                    {"scanner": "door-b", "ticket": "T"},
                    {"scanner": "door-a", "authority_reachable": True},
                    {"scanner": "door-a", "ticket": "T"},
                ]
            )
        )
        engine = Engine(fixture, "unrestricted")
        decisions = engine.apply()
        self.assertEqual(
            [(item.scanner, item.outcome, item.reason) for item in decisions],
            [
                ("door-a", "admit", "admitted from local journal"),
                ("door-b", "admit", "admitted from local journal"),
                ("door-a", "refuse", "already admitted"),
            ],
        )
        self.assertEqual(engine.authority_admits["T"], "door-a")
        self.assertFalse(engine.scanners["door-b"].authority_reachable)
        self.assertEqual(
            [(entry.scanner, entry.ticket) for entry in engine.recorded_admissions()],
            [("door-a", "T"), ("door-b", "T")],
        )
        conflicts = engine.sync()
        self.assertEqual(conflicts[0].scanners, ["door-a", "door-b"])
        self.assertTrue(conflicts[0].happened)

    def test_strict_online_reconnect_can_admit_when_authority_has_no_record(self) -> None:
        fixture = load_fixture(ROOT / "fixtures/07-strict-online-reconnect.json")
        engine = Engine(fixture, "strict-online")
        decisions = engine.apply()
        self.assertEqual(decisions[0].outcome, "refuse")
        self.assertEqual(decisions[0].reason, "authority unreachable")
        self.assertEqual(decisions[1].outcome, "admit")
        self.assertEqual(decisions[1].reason, "admitted by the shared authority")
        self.assertEqual(len(engine.recorded_admissions()), 1)
        self.assertEqual(engine.sync(), [])

    def test_reconnect_after_authority_record_refuses_later_scan(self) -> None:
        fixture = load_fixture(ROOT / "fixtures/08-reconnect-after-authority.json")
        engine = Engine(fixture, "unrestricted")
        decisions = engine.apply()
        self.assertEqual(decisions[0].outcome, "admit")
        self.assertEqual(decisions[0].reason, "admitted by the shared authority")
        self.assertEqual(decisions[1].outcome, "refuse")
        self.assertEqual(decisions[1].reason, "already admitted")
        self.assertEqual(engine.authority_admits["T"], "door-a")
        self.assertEqual(engine.sync(), [])

    def test_scan_only_fixture_still_loads_as_scans(self) -> None:
        fixture = load_fixture(ROOT / "fixtures/01-disconnected-duplicate.json")
        self.assertTrue(all(isinstance(event, Scan) for event in fixture.scans))

    def test_unknown_scanner_reachability_is_refused(self) -> None:
        with self.assertRaises(FixtureError) as caught:
            parse_fixture(
                _base_fixture(
                    scans=[
                        {"scanner": "door-a", "ticket": "T"},
                        {"scanner": "door-z", "authority_reachable": True},
                    ]
                )
            )
        self.assertIn("unknown scanner", str(caught.exception))

    def test_reachability_change_in_the_middle_of_a_scan_is_refused(self) -> None:
        with self.assertRaises(FixtureError) as caught:
            parse_fixture(
                _base_fixture(
                    scans=[
                        {
                            "scanner": "door-a",
                            "ticket": "T",
                            "authority_reachable": True,
                        }
                    ]
                )
            )
        self.assertIn("middle of a scan", str(caught.exception))

    def test_cli_prints_each_pinned_result(self) -> None:
        for relative, policy, expected in CASES:
            with self.subTest(fixture=relative):
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    code = main([relative, "--policy", policy])
                self.assertEqual(code, 0)
                self.assertEqual(stdout.getvalue(), expected)

    def test_demo_runs_all_published_fixtures(self) -> None:
        self.assertEqual(len(DEMO_CASES), 8)
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = main(["demo"])
        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue(), DEMO)

    def test_missing_policy_is_an_error(self) -> None:
        stderr = io.StringIO()
        stdout = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(["fixtures/01-disconnected-duplicate.json"])
        self.assertEqual(code, 2)
        self.assertIn("--policy", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
