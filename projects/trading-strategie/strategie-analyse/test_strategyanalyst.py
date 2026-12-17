import unittest
import os
import json
D = os.path.dirname(os.path.abspath(__file__))

class TestStrategyAnalyst(unittest.TestCase):
    def test_overview_exists(self):
        self.assertTrue(os.path.exists(D + "/strategies_overview.md"))
        with open(D + "/strategies_overview.md", "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Trendfolgende Strategien", content)
        self.assertIn("Options-Strategien", content)
        self.assertIn("Carry Trade", content)

    def test_evaluation_exists(self):
        self.assertTrue(os.path.exists(D + "/strategies_evaluation.md"))
        with open(D + "/strategies_evaluation.md", "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Stärken", content)
        self.assertIn("Schwächen", content)
        self.assertIn("Carry Trade", content)

    def test_simulation_exists(self):
        self.assertTrue(os.path.exists(D + "/backtest_simulation.py"))
        with open(D + "/backtest_simulation.py", "r", encoding="utf-8") as f:
            code = f.read()
        self.assertIn("run_simulation", code)

if __name__ == "__main__":
    unittest.main()
