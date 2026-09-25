from pathlib import Path
import sys
import unittest


API_DIR = Path(__file__).resolve().parents[1] / "app" / "api"
sys.path.insert(0, str(API_DIR))

from reasoning import parse_model_response, safe_reasoning_summary


class ReasoningParserTests(unittest.TestCase):
    def test_complete_private_reasoning_is_separated_from_final_answer(self):
        parsed = parse_model_response(
            "<think>Rahsia: semak fungsi frasa nama.</think>Saya ialah Hakim."
        )
        self.assertEqual(parsed.final_answer, "Saya ialah Hakim.")
        self.assertTrue(parsed.reasoning_present)
        self.assertTrue(parsed.reasoning_complete)
        self.assertNotIn("Rahsia", parsed.final_answer)

    def test_incomplete_reasoning_never_becomes_a_public_answer(self):
        parsed = parse_model_response("<think>Masih menganalisis")
        self.assertEqual(parsed.final_answer, "")
        self.assertFalse(parsed.reasoning_complete)

    def test_safe_summary_is_high_level_and_bounded(self):
        summary = safe_reasoning_summary("comparison", True)
        self.assertEqual(len(summary), 3)
        self.assertIn("Membandingkan", summary[1])
        self.assertEqual(safe_reasoning_summary("comparison", False), [])


if __name__ == "__main__":
    unittest.main()

