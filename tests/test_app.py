"""Three focused tests for the capstone app."""

from pathlib import Path
import sys
import tempfile
import unittest


APP_DIR = Path(__file__).parents[1]
sys.path.insert(0, str(APP_DIR))

from agents import Orchestrator
from db import get_history, save_plan


def valid_input():
    return {
        "farmer_name": "Test Farmer",
        "district": "Unknown District",
        "crop": "Rice",
        "field_area": "2",
        "expected_yield": "3",
        "available_machines": ["No machine"],
        "days_until_sowing": "100",
        "budget": "100000",
        "residue_type": "Rice straw",
        "moisture": "Dry",
        "distance": "10",
        "transport_rate": "5",
    }


class AppTests(unittest.TestCase):
    def test_residue_quantity_uses_stated_ratio(self):
        empty = Orchestrator().run({})
        self.assertEqual(empty["run_status"], "needs_info")
        self.assertIn("available_machines", empty["missing"])

        state = Orchestrator().run(valid_input())
        self.assertEqual(state["run_status"], "complete")
        self.assertEqual(state["assessment"]["ratio"], 1.5)
        self.assertEqual(state["assessment"]["residue_tonnes"], 9.0)

    def test_close_sowing_rejects_long_options(self):
        raw = valid_input()
        raw["days_until_sowing"] = "5"
        raw["available_machines"] = [
            "Mulcher",
            "Baler",
            "Transport vehicle",
        ]
        state = Orchestrator().run(raw)
        options = {item["key"]: item for item in state["options"]}
        self.assertEqual(options["compost"]["status"], "Rejected")
        self.assertEqual(options["mushroom"]["status"], "Rejected")
        self.assertEqual(options["mulching"]["status"], "Eligible")

    def test_plan_requires_approval_before_sqlite_save(self):
        state = {
            "input": {
                "farmer_name": "Test Farmer",
                "district": "Test District",
                "crop": "Rice",
            }
        }
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "history.sqlite"
            with self.assertRaises(PermissionError):
                save_plan(state, approved=False, path=db_path)
            save_plan(state, approved=True, path=db_path)
            history = get_history(path=db_path)
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]["farmer_name"], "Test Farmer")


if __name__ == "__main__":
    unittest.main()
