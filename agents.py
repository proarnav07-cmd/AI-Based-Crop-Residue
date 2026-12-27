"""Four deterministic agents and a small orchestrator."""

from datetime import date, timedelta
from pathlib import Path
import json

from rag import retrieve


BASE_DIR = Path(__file__).parent
RATES = json.loads((BASE_DIR / "data" / "sample_rates.json").read_text(encoding="utf-8"))
DEMAND = json.loads((BASE_DIR / "data" / "demand_sample.json").read_text(encoding="utf-8"))


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _normalize(raw):
    normalized = dict(raw)
    for key in (
        "field_area",
        "expected_yield",
        "days_until_sowing",
        "budget",
        "distance",
        "transport_rate",
    ):
        normalized[key] = _number(raw.get(key))
    machines = raw.get("available_machines")
    normalized["available_machines"] = (
        list(machines) if isinstance(machines, (list, tuple)) else []
    )
    return normalized


class AssessmentAgent:
    """Estimate residue quantity using a stated crop ratio."""

    def run(self, state):
        info = state["input"]
        crop = info["crop"]
        ratio_data = RATES["crop_residue_ratios"][crop]
        yield_tonnes = info["field_area"] * info["expected_yield"]
        residue_tonnes = yield_tonnes * ratio_data["ratio"]
        state["assessment"] = {
            "crop_yield_tonnes": round(yield_tonnes, 2),
            "residue_tonnes": round(residue_tonnes, 2),
            "ratio": ratio_data["ratio"],
            "formula": "field area × yield per acre × residue-to-crop ratio",
            "source": ratio_data["source"],
            "assumption": "Yield is entered as tonnes per acre.",
        }


class OptionsAgent:
    """Retrieve local knowledge and reject unsuitable options."""

    def _reason(self, key, info, days):
        option = RATES["options"][key]
        reasons = []
        machines = set(info["available_machines"])
        if days < option["time_days"]:
            reasons.append(
                f"Needs {option['time_days']} days but only {days} days remain."
            )
        if key == "mulching" and not (machines & {"Mulcher", "Rotavator"}):
            reasons.append("A mulcher or rotavator is not available.")
        if key == "fodder" and info["crop"] not in {"Rice", "Wheat", "Maize"}:
            reasons.append("This crop is not in the starter fodder suitability list.")
        if key == "fodder" and info["moisture"] != "Dry":
            reasons.append("Dry residue is required by the starter assumption.")
        if key == "mushroom" and info["crop"] not in {"Rice", "Wheat"}:
            reasons.append("The starter mushroom list covers rice or wheat straw only.")
        if key == "mushroom" and info["moisture"] != "Dry":
            reasons.append("Dry straw is required for the starter mushroom method.")
        if key == "biogas" and "Biogas digester" not in machines:
            reasons.append("A biogas digester is not available.")
        if key == "biogas" and info["moisture"] != "Wet":
            reasons.append("Wet residue is required by the starter biogas assumption.")
        if key == "biomass_sale" and not (machines & {"Baler", "Transport vehicle"}):
            reasons.append("A baler or transport vehicle is not available.")
        if key == "biomass_sale" and info["moisture"] != "Dry":
            reasons.append("Dry residue is required for the starter biomass-sale method.")
        if key == "mulching" and info["moisture"] != "Dry":
            reasons.append("Dry residue is required for the starter mulching method.")
        return reasons

    def run(self, state):
        info = state["input"]
        options = []
        rag_sources = []
        for key, rate in RATES["options"].items():
            reasons = self._reason(key, info, info["days_until_sowing"])
            rag = retrieve(f"{key} {info['crop']} {info['residue_type']} {info['moisture']}", 1)
            source = rag[0] if rag else None
            if source:
                rag_sources.append(source)
            eligible = not reasons
            options.append(
                {
                    "key": key,
                    "title": rate["title"],
                    "status": "Eligible" if eligible else "Rejected",
                    "feasibility": "Medium" if eligible else "Low",
                    "reason": (
                        "No starter-rule conflict found."
                        if eligible
                        else " ".join(reasons)
                    ),
                    "rag_source": source["source"] if source else "No local source found",
                    "rag_text": source["text"] if source else "",
                }
            )
        state["options"] = options
        state["rag_sources"] = rag_sources


class CostImpactAgent:
    """Calculate cost, income, net result, time, and emissions."""

    def _demand(self, district, crop):
        districts = DEMAND.get("districts", {})
        for name, crops in districts.items():
            if name.casefold() == district.casefold():
                return crops.get(crop)
        return None

    def run(self, state):
        info = state["input"]
        residue = state["assessment"]["residue_tonnes"]
        demand = self._demand(info["district"], info["crop"])
        comparisons = []
        for option in state["options"]:
            rate = RATES["options"][option["key"]]
            base_cost = rate["cost_per_acre"] * info["field_area"]
            transport_cost = 0.0
            if rate["transport_required"]:
                transport_cost = info["distance"] * info["transport_rate"]
            cost = base_cost + transport_cost

            income = 0.0
            demand_text = "Unknown - no income counted"
            demand_known = False
            if demand and rate["income_eligible"]:
                demand_known = True
                demand_text = f"SAMPLE: {demand['demand']} - no buyer identified"
                income = residue * demand["price_per_tonne"]

            net = income - cost
            status = option["status"]
            reason = option["reason"]
            feasibility = option["feasibility"]
            if status == "Eligible" and cost > info["budget"]:
                status = "Rejected"
                feasibility = "Low"
                reason = (
                    f"Estimated cost {cost:,.0f} INR exceeds the "
                    f"{info['budget']:,.0f} INR budget."
                )
            elif status == "Eligible" and not demand_known:
                feasibility = "Medium"
                reason = "Starter rules fit, but nearby demand is unknown."
            elif status == "Eligible" and demand_known:
                feasibility = "High"
                reason = "Starter rules fit and SAMPLE demand is available."

            comparisons.append(
                {
                    **option,
                    "status": status,
                    "feasibility": feasibility,
                    "reason": reason,
                    "cost": round(cost, 2),
                    "income": round(income, 2),
                    "net": round(net, 2),
                    "time_days": rate["time_days"],
                    "emissions_avoided": round(
                        residue * rate["emission_factor"], 2
                    ),
                    "transport_cost": round(transport_cost, 2),
                    "nearby_demand": demand_text,
                    "demand_known": demand_known,
                    "source_details": {
                        "cost": (
                            f"{rate['source']}; cost = area × cost_per_acre "
                            "+ transport."
                        ),
                        "income": (
                            "SAMPLE demand and price × residue"
                            if demand_known
                            else "Unknown demand; income is 0."
                        ),
                        "net": "income - cost",
                        "time": f"SAMPLE time: {rate['time_days']} days",
                        "emissions": (
                            f"residue × SAMPLE emission factor "
                            f"{rate['emission_factor']}."
                        ),
                        "transport": (
                            "distance × transport rate; "
                            "SAMPLE per-km rate assumption"
                            if rate["transport_required"]
                            else "No transport cost for this in-field option."
                        ),
                    },
                }
            )
        state["comparisons"] = comparisons
        state["demand_status"] = (
            "SAMPLE demand known" if demand else "Unknown"
        )


class ActionPlanAgent:
    """Choose the best eligible option and make a dated plan."""

    def _dated_steps(self, option, today):
        rate = RATES["options"][option["key"]]
        return [
            {
                "date": (today + timedelta(days=step["offset"])).isoformat(),
                "text": step["text"],
            }
            for step in rate["steps"]
        ]

    def run(self, state):
        eligible = [
            item for item in state["comparisons"] if item["status"] == "Eligible"
        ]
        eligible.sort(key=lambda item: item["net"], reverse=True)
        best = eligible[0] if eligible else None
        backup = eligible[1] if len(eligible) > 1 else None
        today = date.today()
        state["action_plan"] = {
            "best": best,
            "backup": backup,
            "best_steps": self._dated_steps(best, today) if best else [],
            "backup_steps": self._dated_steps(backup, today) if backup else [],
            "next_sowing_date": (
                today + timedelta(days=state["input"]["days_until_sowing"])
            ).isoformat(),
            "message": (
                "No option passed the starter rules."
                if not best
                else "Check the plan with an agriculture officer."
            ),
        }


class Orchestrator:
    """Run agents in order while sharing one state object."""

    REQUIRED = (
        "farmer_name",
        "district",
        "crop",
        "field_area",
        "expected_yield",
        "available_machines",
        "days_until_sowing",
        "budget",
        "residue_type",
        "moisture",
        "distance",
        "transport_rate",
    )

    def __init__(self):
        self.assessment = AssessmentAgent()
        self.options = OptionsAgent()
        self.cost_impact = CostImpactAgent()
        self.action_plan = ActionPlanAgent()

    def _validate(self, state):
        raw = state["input"]
        normalized = _normalize(raw)
        missing = []
        invalid = []
        for key in self.REQUIRED:
            value = raw.get(key)
            if value in (None, "", []) or (
                isinstance(value, str) and not value.strip()
            ):
                missing.append(key)
        for key in (
            "field_area",
            "expected_yield",
            "days_until_sowing",
            "budget",
            "distance",
            "transport_rate",
        ):
            if key not in missing and normalized[key] is None:
                invalid.append(key)
        if "crop" not in missing and raw["crop"] not in RATES["crop_residue_ratios"]:
            invalid.append("crop")
        if "moisture" not in missing and raw["moisture"] not in {"Dry", "Wet"}:
            invalid.append("moisture")
        if "available_machines" not in missing and not isinstance(
            raw["available_machines"], (list, tuple)
        ):
            invalid.append("available_machines")
        for key in ("field_area", "expected_yield"):
            if normalized.get(key) is not None and normalized[key] <= 0:
                invalid.append(key)
        for key in ("days_until_sowing", "budget", "distance", "transport_rate"):
            if normalized.get(key) is not None and normalized[key] < 0:
                invalid.append(key)
        if normalized["available_machines"] and "No machine" in normalized[
            "available_machines"
        ] and len(normalized["available_machines"]) > 1:
            invalid.append("available_machines")
        state["input"] = normalized
        return missing, invalid

    def run(self, raw_input, callback=None):
        if not isinstance(raw_input, dict):
            raw_input = {}
        state = {
            "input": raw_input,
            "run_status": "running",
            "missing": [],
            "invalid": [],
            "warnings": [],
        }
        missing, invalid = self._validate(state)
        state["missing"] = missing
        state["invalid"] = invalid
        if missing or invalid:
            state["run_status"] = "needs_info"
            if callback:
                callback("Orchestrator", "Missing or invalid information.")
            return state

        if callback:
            callback("Assessment", "Estimating residue quantity...")
        self.assessment.run(state)
        if callback:
            callback("Options", "Retrieving local knowledge and rejecting unsuitable options...")
        self.options.run(state)
        if callback:
            callback("Cost and Impact", "Calculating cost, income, net, time, and emissions...")
        self.cost_impact.run(state)
        if callback:
            callback("Action Plan", "Choosing a best option and backup...")
        self.action_plan.run(state)

        state["warnings"] = [
            "All rates and ratios are SAMPLE starter data.",
            "Unknown demand is not counted as income.",
            "Check every result with an agriculture officer.",
        ]
        state["run_status"] = "complete"
        if callback:
            callback("Orchestrator", "Assessment complete.")
        return state
