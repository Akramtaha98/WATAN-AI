"""Regression for explicit entities introduced by the preceding grammar answer."""
import asyncio
import unittest

from api.query_contextualizer import ContextualizationError, reformulate_query


class NoModel:
    async def complete(self, messages):
        raise AssertionError("deterministic resolution must not call the model")


class ContextEntities(unittest.TestCase):
    query = "Berikan dua contoh ayat yang betul untuk setiap satu daripada kata tersebut"
    history = [
        {"role": "user", "content": "Terangkan kata pemeri."},
        {"role": "assistant", "content": "Kata pemeri ialah ‘ialah’ dan ‘adalah’. Ialah hadir sebelum frasa nama; adalah sebelum frasa adjektif atau frasa sendi nama."},
    ]

    def resolve(self, history):
        return asyncio.run(reformulate_query(history, self.query, NoModel()))

    def test_exact_reported_followup_keeps_each_entity_and_operation(self):
        result = self.resolve(self.history)
        self.assertIn(self.query, result)
        self.assertIn('"ialah", "adalah"', result)

    def test_explicit_user_entities_still_win_over_assistant(self):
        result = self.resolve([
            {"role": "user", "content": "Bandingkan 'ialah' dengan 'adalah'."},
            {"role": "assistant", "content": "Bandingkan ‘dan’ dan ‘serta’ sebaliknya."},
        ])
        self.assertIn('"ialah", "adalah"', result)
        self.assertNotIn('"serta"', result)

    def test_unrelated_assistant_entities_are_not_promoted(self):
        for history in (
            [{"role": "user", "content": "Terangkan perkhidmatan kerajaan."},
             {"role": "assistant", "content": "Perkhidmatan ‘KUSKOP’ dan ‘MARA’."}],
            self.history + [{"role": "user", "content": "Sekarang bincangkan fotosintesis."},
                            {"role": "assistant", "content": "Kata pemeri ialah dan adalah."}],
            [self.history[-1]],
        ):
            with self.subTest(history=history), self.assertRaises(ContextualizationError):
                self.resolve(history)


if __name__ == "__main__":
    unittest.main()
