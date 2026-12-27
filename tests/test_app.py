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
        "residue_source": "Field residue",
        "field_area": "2",
        "expected_yield": "3",
        "actual_residue_tonnes": None,
        "available_machines": ["No machine"],
        "days_until_sowing": "100",
        "budget": "100000",
        "residue_type": "Rice straw",
        "reuse_methods": ["Fodder", "Household fuel"],
        "already_reused_tonnes": "3",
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
        self.assertEqual(state["assessment"]["already_reused_tonnes"], 3.0)
        self.assertEqual(state["assessment"]["surplus_tonnes"], 6.0)

        no_surplus = valid_input()
        no_surplus["already_reused_tonnes"] = "9"
        no_surplus_state = Orchestrator().run(no_surplus)
        self.assertEqual(no_surplus_state["run_status"], "complete")
        self.assertEqual(no_surplus_state["comparisons"], [])
        self.assertIsNone(no_surplus_state["action_plan"]["best"])

        processing = valid_input()
        processing["residue_source"] = "Processing residue"
        processing["field_area"] = None
        processing["expected_yield"] = None
        processing["actual_residue_tonnes"] = "4"
        processing["already_reused_tonnes"] = "1"
        processing["residue_type"] = "Rice husk"
        processing["reuse_methods"] = ["Sold"]
        processing_state = Orchestrator().run(processing)
        self.assertEqual(processing_state["assessment"]["residue_tonnes"], 4.0)
        self.assertEqual(processing_state["assessment"]["surplus_tonnes"], 3.0)

        too_much_reuse = valid_input()
        too_much_reuse["already_reused_tonnes"] = "10"
        too_much_state = Orchestrator().run(too_much_reuse)
        self.assertEqual(too_much_state["run_status"], "needs_info")
        self.assertIn("already_reused_tonnes", too_much_state["invalid"])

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

    def test_result_gives_a_farmer_action_for_true_surplus(self):
        state = Orchestrator().run(valid_input())
        self.assertIn("today_action", state["action_plan"])
        self.assertIn("before_spending", state["action_plan"])
        self.assertGreater(state["assessment"]["surplus_tonnes"], 0)
        self.assertTrue(all("usefulness" in item for item in state["comparisons"]))
        self.assertTrue(all(0 <= item["usefulness"] <= 100 for item in state["comparisons"]))

        no_surplus = valid_input()
        no_surplus["already_reused_tonnes"] = "9"
        state = Orchestrator().run(no_surplus)
        self.assertIn("No new spending", state["action_plan"]["before_spending"])


if __name__ == "__main__":
    unittest.main()
