import unittest

from seirei.priority import tally, validate_order
from seirei.router import ReplyError


def ballot(order, units=100):
    return {"state": "ranked", "order": list(order), "units": units}


class PriorityTests(unittest.TestCase):
    def test_exact_permutation_only(self):
        ids = ["C1", "C2"]
        self.assertEqual(validate_order({"order": ids[::-1]}, ids), ids[::-1])
        for answer in (None, ids, {}, {"order": ids, "units": 999}, {"order": "C1,C2"},
                       {"order": ["C1"]}, {"order": ["C1", "C1"]}, {"order": ["C1", "P2"]},
                       {"order": ["C1", ["C2"]]}, {"order": ["C1", "C2", "abstain"]}):
            with self.subTest(answer=answer), self.assertRaises(ReplyError):
                validate_order(answer, ids)

    def test_quorum_uses_seats_not_weight_even_for_one_candidate(self):
        rows = [ballot("A", 200), ballot("A", 150), {"state": "error"}, {"state": "error"}]
        result = tally("A", rows)
        self.assertEqual(result["required"], 3)
        self.assertEqual(result["state"], "needsRanks")
        self.assertEqual(result["scores"], [])
        rows[2] = ballot("A", 50)
        self.assertEqual(tally("A", rows)["winner"], "A")

    def test_weighted_borda_uses_all_positions(self):
        result = tally("ABC", [ballot("BCA", 51), ballot("BCA", 55), ballot("ACB", 172)])
        self.assertEqual(result["winner"], "A")
        self.assertEqual([(s["id"], s["points"], s["first"]) for s in result["scores"]],
                         [("A", 344, 172), ("C", 278, 0), ("B", 212, 106)])

    def test_first_preferences_break_tie_before_user_ruling(self):
        result = tally("ABC", [ballot(s) for s in ("ABC", "BAC", "BAC", "CAB")])
        self.assertEqual(result["winner"], "B")
        self.assertEqual(result["scores"][0]["points"], result["scores"][1]["points"])
        result = tally("ABC", [ballot("ABC"), ballot("BAC")])
        self.assertEqual(result["state"], "rankTie")
        self.assertNotIn("winner", result)
        self.assertEqual(result["ties"], ["A", "B"])
        self.assertEqual([r["rank"] for r in result["scores"]], [1, 1, 3])
