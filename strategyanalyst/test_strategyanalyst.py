import unittest
import os
import json

class TestStrategyAnalyst(unittest.TestCase):
    def test_overview_exists(self):
        self.assertTrue(os.path.exists("strategyanalyst/strategies_overview.md"))
        with open("strategyanalyst/strategies_overview.md", "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Trendfolgende Strategien", content)

    def test_evaluation_exists(self):
        self.assertTrue(os.path.exists("strategyanalyst/strategies_evaluation.md"))
        with open("strategyanalyst/strategies_evaluation.md", "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Stärken", content)
        self.assertIn("Schwächen", content)

if __name__ == "__main__":
    unittest.main()
