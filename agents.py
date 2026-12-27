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
        "actual_residue_tonnes",
        "already_reused_tonnes",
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
    reuse_methods = raw.get("reuse_methods")
    normalized["reuse_methods"] = (
        list(reuse_methods) if isinstance(reuse_methods, (list, tuple)) else []
    )
    return normalized


class AssessmentAgent:
    """Estimate total residue, existing reuse, and true surplus."""

    def run(self, state):
        info = state["input"]
        if info["residue_source"] == "Field residue":
            crop = info["crop"]
            ratio_data = RATES["crop_residue_ratios"][crop]
            yield_tonnes = info["field_area"] * info["expected_yield"]
            total_tonnes = yield_tonnes * ratio_data["ratio"]
            formula = "field area × yield per acre × residue-to-crop ratio"
            source = ratio_data["source"]
            assumption = "Yield is entered as tonnes per acre."
            ratio = ratio_data["ratio"]
        else:
            yield_tonnes = None
            total_tonnes = info["actual_residue_tonnes"]
            formula = "farmer-entered actual processing residue quantity"
            source = "Farmer-entered actual quantity"
            assumption = "Processing residue uses a direct quantity, not a field ratio."
            ratio = None

        reused_tonnes = info["already_reused_tonnes"]
        surplus_tonnes = max(0.0, total_tonnes - reused_tonnes)
        state["assessment"] = {
            "crop_yield_tonnes": (
                round(yield_tonnes, 2) if yield_tonnes is not None else None
            ),
            "residue_tonnes": round(total_tonnes, 2),
            "total_residue_tonnes": round(total_tonnes, 2),
            "already_reused_tonnes": round(reused_tonnes, 2),
            "surplus_tonnes": round(surplus_tonnes, 2),
            "ratio": ratio,
            "formula": formula,
            "source": source,
            "assumption": assumption,
            "reuse_methods": info["reuse_methods"],
            "surplus_formula": "total residue - already reused residue",
        }


class OptionsAgent:
    """Retrieve local knowledge and reject unsuitable options."""

    def _reason(self, key, info, days):
        option = RATES["options"][key]
        reasons = []
        machines = set(info["available_machines"])
        if info["residue_source"] == "Processing residue" and key == "mulching":
            reasons.append("Mulching is for field residue, not processing residue.")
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
        if state["assessment"]["surplus_tonnes"] <= 0:
            state["options"] = options
            state["rag_sources"] = rag_sources
            return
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

    def _usefulness(self, option, info, cost, net, demand_known, status, rate):
        """Return an explainable 0-100 practical usefulness score.

        This is a decision-support score, not a probability or a guaranteed
        income estimate. It rewards a suitable, affordable, quick option and
        gives a small credit to safe in-field options when demand is unknown.
        """
        if status == "Rejected":
            return 0

        budget = info["budget"]
        affordability = (
            20
            if cost <= 0
            else max(0, min(20, round(20 * (1 - cost / budget))))
            if budget > 0
            else 0
        )
        economics = (
            20
            if demand_known and net > 0
            else 10
            if demand_known and net == 0
            else 6
            if not rate["transport_required"] and option["key"] in {"mulching", "compost"}
            else 2
        )
        available_days = max(info["days_until_sowing"], 1)
        time_score = round(
            10 * max(0, min(1, 1 - rate["time_days"] / available_days))
        )
        max_emission_factor = max(
            item["emission_factor"] for item in RATES["options"].values()
        )
        environment = round(
            10 * rate["emission_factor"] / max_emission_factor
        )
        return min(100, 40 + affordability + economics + time_score + environment)

    def _demand(self, district, crop):
        districts = DEMAND.get("districts", {})
        for name, crops in districts.items():
            if name.casefold() == district.casefold():
                return crops.get(crop)
        return None

    def run(self, state):
        info = state["input"]
        residue = state["assessment"]["surplus_tonnes"]
        demand = self._demand(info["district"], info["crop"])
        comparisons = []
        for option in state["options"]:
            rate = RATES["options"][option["key"]]
            if info["residue_source"] == "Field residue":
                base_cost = rate["cost_per_acre"] * info["field_area"]
            else:
                base_cost = rate["processing_cost_per_tonne"] * residue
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

            usefulness = self._usefulness(
                option,
                info,
                cost,
                net,
                demand_known,
                status,
                rate,
            )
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
                    "usefulness": usefulness,
                    "usefulness_basis": (
                        "Fit 40% + affordability 20% + economics/demand 20% "
                        "+ time 10% + emissions benefit 10%."
                    ),
                    "source_details": {
                        "cost": (
                            f"{rate['source']}; field cost = area × cost_per_acre; "
                            "processing cost = surplus × SAMPLE cost per tonne."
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

    def _rank(self, item, info):
        """Prefer a practical route over a merely less-negative calculation."""
        if item["demand_known"] and item["net"] >= 0:
            return 4000 + item["net"]
        if info["residue_source"] == "Field residue" and item["key"] == "mulching":
            return 3000 - item["cost"]
        if item["key"] == "compost":
            return 2500 - item["cost"]
        if not item["demand_known"] and item["transport_cost"] == 0:
            return 1500 - item["cost"]
        return 500 - item["cost"]

    def _farmer_guidance(self, best, info):
        if not best:
            return {
                "today_action": (
                    "Do not burn or spend money yet. Take the residue details to "
                    "an agriculture officer or local service provider."
                ),
                "before_spending": (
                    "Confirm a safe method, local acceptance, total cost, and who "
                    "will take the residue."
                ),
            }
        if best["demand_known"] and best["net"] >= 0:
            return {
                "today_action": (
                    f"Call the local {best['title'].lower()} contact and confirm "
                    "acceptance of your crop, moisture, quantity, price, and pickup."
                ),
                "before_spending": (
                    "Do not arrange transport until the buyer or user confirms "
                    "the quantity, rate, and collection date."
                ),
            }
        if best["key"] == "mulching":
            return {
                "today_action": (
                    "Keep the surplus on the field and ask an officer or machine "
                    "operator to test mulching on a small area."
                ),
                "before_spending": (
                    "Confirm the machine, field moisture, and crop suitability "
                    "before paying for the full field."
                ),
            }
        if best["key"] == "compost":
            return {
                "today_action": (
                    "Choose a safe space and ask for a local compost method using "
                    "the residue you actually have."
                ),
                "before_spending": (
                    "Confirm water, labour, time, and a safe place before making "
                    "the full pile."
                ),
            }
        return {
            "today_action": (
                "Ask a local officer or provider to confirm who can accept this "
                "surplus before you move or burn it."
            ),
            "before_spending": (
                "The result has no confirmed local demand, so treat the cost and "
                "income as SAMPLE only."
            ),
        }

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
        eligible.sort(
            key=lambda item: (
                item["usefulness"],
                self._rank(item, state["input"]),
            ),
            reverse=True,
        )
        best = eligible[0] if eligible else None
        backup = eligible[1] if len(eligible) > 1 else None
        today = date.today()
        if state["assessment"]["surplus_tonnes"] <= 0:
            state["action_plan"] = {
                "best": None,
                "backup": None,
                "best_steps": [],
                "backup_steps": [],
                "next_sowing_date": (
                    today + timedelta(days=state["input"]["days_until_sowing"])
                ).isoformat(),
                "message": (
                    "No surplus residue remains after existing reuse. "
                    "No new option is needed."
                ),
                "today_action": (
                    "Continue the reuse or sale you already use. There is no "
                    "extra residue for this assessment."
                ),
                "before_spending": "No new spending is recommended.",
            }
            return
        guidance = self._farmer_guidance(best, state["input"])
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
            **guidance,
        }


class Orchestrator:
    """Run agents in order while sharing one state object."""

    BASE_REQUIRED = (
        "farmer_name",
        "district",
        "crop",
        "residue_source",
        "available_machines",
        "days_until_sowing",
        "budget",
        "residue_type",
        "moisture",
        "distance",
        "transport_rate",
        "already_reused_tonnes",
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
        for key in self.BASE_REQUIRED:
            value = raw.get(key)
            if value in (None, "", []) or (
                isinstance(value, str) and not value.strip()
            ):
                missing.append(key)

        source = raw.get("residue_source")
        if source == "Field residue":
            for key in ("field_area", "expected_yield"):
                value = raw.get(key)
                if value in (None, "", []) or (
                    isinstance(value, str) and not value.strip()
                ):
                    missing.append(key)
                elif normalized[key] is None:
                    invalid.append(key)
        elif source == "Processing residue":
            value = raw.get("actual_residue_tonnes")
            if value in (None, "", []) or (
                isinstance(value, str) and not value.strip()
            ):
                missing.append("actual_residue_tonnes")
            elif normalized["actual_residue_tonnes"] is None:
                invalid.append("actual_residue_tonnes")
        elif "residue_source" not in missing:
            invalid.append("residue_source")

        for key in (
            "already_reused_tonnes",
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
        if (
            normalized["already_reused_tonnes"] is not None
            and normalized["already_reused_tonnes"] < 0
        ):
            invalid.append("already_reused_tonnes")
        if (
            normalized["already_reused_tonnes"] is not None
            and normalized["already_reused_tonnes"] > 0
            and not normalized["reuse_methods"]
        ):
            missing.append("reuse_methods")
        if "available_machines" not in missing and not isinstance(
            raw["available_machines"], (list, tuple)
        ):
            invalid.append("available_machines")
        for key in ("field_area", "expected_yield", "actual_residue_tonnes"):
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
        if (
            state["assessment"]["already_reused_tonnes"]
            > state["assessment"]["residue_tonnes"]
        ):
            state["invalid"].append("already_reused_tonnes")
            state["run_status"] = "needs_info"
            if callback:
                callback("Assessment", "Existing reuse exceeds total residue.")
            return state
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
