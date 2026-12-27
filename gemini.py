"""Optional Gemini API wrapper. All calculations stay in Python."""

import json
import os
from pathlib import Path
import urllib.error
import urllib.request

from dotenv import load_dotenv


load_dotenv(Path(__file__).parent / ".env")


def _summary(state):
    plan = state.get("action_plan", {})
    best = plan.get("best")
    comparisons = state.get("comparisons", [])
    values = [
        {
            "option": item["title"],
            "status": item["status"],
            "cost_inr": item["cost"],
            "income_inr": item["income"],
            "net_inr": item["net"],
            "time_days": item["time_days"],
            "emissions_tco2e": item["emissions_avoided"],
            "demand": item["nearby_demand"],
        }
        for item in comparisons
    ]
    return {
        "assessment": {
            "total_residue_tonnes": state.get("assessment", {}).get(
                "residue_tonnes"
            ),
            "already_reused_tonnes": state.get("assessment", {}).get(
                "already_reused_tonnes"
            ),
            "surplus_tonnes": state.get("assessment", {}).get(
                "surplus_tonnes"
            ),
        },
        "best_option": best["title"] if best else None,
        "python_calculated_values": values,
        "warning": "Use only these values. Do not recalculate or invent prices, buyers, or facts.",
    }


def explain(state, language="English"):
    """Explain Python-calculated results; return a safe fallback on any API error."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip()
    if not api_key:
        return "Gemini is not configured; local Python results are still available."

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    language_instruction = (
        "Respond in Hindi using simple farmer-friendly language."
        if language.casefold() in {"hi", "hindi"}
        else "Respond in plain English."
    )
    prompt = (
        "You are a simple agricultural assistant. Explain the JSON in simple "
        "farmer-friendly language. "
        + language_instruction
        + " "
        "for a first-year student and farmer. Do not calculate, add prices, add buyers, "
        "or claim certainty. Mention that SAMPLE values need officer verification.\n"
        + json.dumps(_summary(state), ensure_ascii=False)
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 220},
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            result = json.loads(response.read().decode("utf-8"))
        return result["candidates"][0]["content"]["parts"][0]["text"]
    except (
        urllib.error.URLError,
        TimeoutError,
        json.JSONDecodeError,
        OSError,
        KeyError,
        IndexError,
        ValueError,
    ):
        return "Gemini is unavailable. Local Python results are still shown."
