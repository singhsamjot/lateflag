import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

REQUIRED_LIMITS = (
    "Unrestricted disconnected scanners cannot guarantee that a ticket is admitted only once.",
    "Synchronization cannot reverse a physical admission.",
    "Assigned-gate policy reduces cross-gate risk and does not make admission unique.",
    "Strict online refuses when the authority is unreachable.",
    "A fixture can change reachability mid-run.",
    "A reconnect uploads local admissions and does not reverse them.",
    "A still-disconnected scanner can still admit the same ticket.",
    "The final sync still only reports.",
    "The idea is not new.",
    "This is not a door app and has not been used at a real event.",
)


class ReadmeLimitTests(unittest.TestCase):
    def test_command_section_states_the_limits(self) -> None:
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        start = text.index("## See it on your machine")
        rest = text[start + 1 :]
        next_heading = rest.find("\n## ")
        section = rest if next_heading == -1 else rest[:next_heading]
        self.assertIn("python3 -m lateflag demo", section)
        for sentence in REQUIRED_LIMITS:
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, section)


if __name__ == "__main__":
    unittest.main()
