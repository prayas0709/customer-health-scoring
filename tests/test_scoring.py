"""Tests for the factors, the score and the evaluation maths."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scoring"))

import factors                      # noqa: E402
from score import auc, calibration, precision_at, score_account   # noqa: E402


def account(**over):
    base = {
        "id": "ACC-1", "name": "Test Co", "plan": "growth", "arr": 100000, "seats": 50, "seats_active": 45,
        "daily_usage": [10] * 90, "tickets_30d": 2, "p1_tickets_30d": 0, "first_response_hours": 3.0,
        "invoice_days_late": 0, "exec_logins_30d": 8, "churned": False,
    }
    base.update(over)
    return base


class FactorTests(unittest.TestCase):
    def test_every_factor_is_bounded(self):
        for name, fn in factors.FACTORS.items():
            risk, why = fn(account())
            self.assertGreaterEqual(risk, 0.0, name)
            self.assertLessEqual(risk, 1.0, name)
            self.assertTrue(why, name)

    def test_usage_decline_raises_risk(self):
        flat = factors.usage_trend(account(daily_usage=[10] * 90))[0]
        falling = factors.usage_trend(account(daily_usage=[20] * 60 + [5] * 30))[0]
        self.assertLess(flat, 0.05)
        self.assertGreater(falling, 0.5)

    def test_late_invoice_and_support_load_raise_risk(self):
        self.assertEqual(factors.billing(account())[0], 0.0)
        self.assertGreater(factors.billing(account(invoice_days_late=30))[0], 0.9)
        self.assertGreater(factors.support_load(account(tickets_30d=10, p1_tickets_30d=3))[0], 0.9)

    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(sum(factors.WEIGHTS.values()), 1.0, places=6)


class ScoreTests(unittest.TestCase):
    def test_score_is_weighted_sum_and_bounded(self):
        scored = score_account(account())
        self.assertGreaterEqual(scored["score"], 0.0)
        self.assertLessEqual(scored["score"], 100.0)
        manual = 100 * sum(factors.WEIGHTS[n] * scored["factors"][n]["risk"] for n in factors.WEIGHTS)
        self.assertAlmostEqual(scored["score"], round(manual, 1), places=1)

    def test_worst_case_scores_higher_than_best(self):
        bad = score_account(account(daily_usage=[30] * 60 + [5] * 30, seats_active=5,
                                    tickets_30d=12, p1_tickets_30d=4, invoice_days_late=30, exec_logins_30d=0))
        good = score_account(account(daily_usage=[10] * 90, seats_active=50, tickets_30d=0,
                                     p1_tickets_30d=0, invoice_days_late=0, exec_logins_30d=10))
        self.assertGreater(bad["score"], good["score"] + 40)

    def test_auc_on_a_known_ranking(self):
        perfect = [{"score": 90, "churned": True}, {"score": 80, "churned": True}, {"score": 10, "churned": False}, {"score": 5, "churned": False}]
        self.assertEqual(auc(perfect), 1.0)
        inverted = [{"score": 5, "churned": True}, {"score": 10, "churned": False}]
        self.assertEqual(auc(inverted), 0.0)
        tied = [{"score": 5, "churned": True}, {"score": 5, "churned": False}]
        self.assertEqual(auc(tied), 0.5)

    def test_precision_at_k_and_calibration(self):
        rows = [{"score": 9, "churned": True}, {"score": 8, "churned": True}, {"score": 7, "churned": False}, {"score": 6, "churned": False}]
        self.assertEqual(precision_at(rows, 2), 1.0)
        slices = calibration(rows, buckets=2)
        self.assertEqual(len(slices), 2)
        self.assertEqual(slices[0]["churned"], 2)
        self.assertEqual(slices[1]["churned"], 0)


if __name__ == "__main__":
    unittest.main()
