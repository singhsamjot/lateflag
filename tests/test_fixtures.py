import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from lateflag.cli import DEMO_CASES, main, run_one
from lateflag.engine import Engine
from lateflag.fixture import load_fixture
from lateflag.report import FORBIDDEN_UNDO_PHRASES
from tests.expected import DEMO, FIXTURE_01, FIXTURE_02, FIXTURE_03, FIXTURE_04, FIXTURE_05


ROOT = Path(__file__).resolve().parents[1]

CASES = (
    ("fixtures/01-disconnected-duplicate.json", "unrestricted", FIXTURE_01),
    ("fixtures/02-shared-authority.json", "unrestricted", FIXTURE_02),
    ("fixtures/03-assigned-gate.json", "assigned-gate", FIXTURE_03),
    ("fixtures/04-strict-online-unreachable.json", "strict-online", FIXTURE_04),
    ("fixtures/05-same-scanner-repeat.json", "unrestricted", FIXTURE_05),
)


class FixtureResultTests(unittest.TestCase):
    def test_five_published_results_are_pinned(self) -> None:
        for relative, policy, expected in CASES:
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

    def test_cli_prints_each_pinned_result(self) -> None:
        for relative, policy, expected in CASES:
            with self.subTest(fixture=relative):
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    code = main([relative, "--policy", policy])
                self.assertEqual(code, 0)
                self.assertEqual(stdout.getvalue(), expected)

    def test_demo_runs_all_five_fixtures(self) -> None:
        self.assertEqual(len(DEMO_CASES), 5)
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
