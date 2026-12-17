import unittest
import os
import json

class TestStrategyAnalyst(unittest.TestCase):
    def test_overview_exists(self):
        self.assertTrue(os.path.exists("strategyanalyst/strategies_overview.md"))
        with open("strategyanalyst/strategies_overview.md", "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Trendfolgende Strategien", content)
        self.assertIn("Options-Strategien", content)
        self.assertIn("Carry Trade", content)

    def test_evaluation_exists(self):
        self.assertTrue(os.path.exists("strategyanalyst/strategies_evaluation.md"))
        with open("strategyanalyst/strategies_evaluation.md", "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Stärken", content)
        self.assertIn("Schwächen", content)
        self.assertIn("Carry Trade", content)

    def test_simulation_exists(self):
        self.assertTrue(os.path.exists("strategyanalyst/backtest_simulation.py"))
        with open("strategyanalyst/backtest_simulation.py", "r", encoding="utf-8") as f:
            code = f.read()
        self.assertIn("run_simulation", code)

if __name__ == "__main__":
    unittest.main()
