"""Streamlit UI for the crop residue circular economy system."""

from pathlib import Path
import os
import sqlite3

import pandas as pd
import streamlit as st

from agents import Orchestrator
from db import get_history, save_plan
from gemini import explain
from i18n import tr


st.set_page_config(
    page_title="Crop Residue Circular Economy",
    page_icon="🌱",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp { background: #f6fbf7; }
    [data-testid="stSidebar"] { background: #e9f7ec; }
    h1, h2, h3 { color: #176b35; }
    .stButton > button {
        background: #247a45; color: white; border: none; border-radius: 10px;
    }
    .stMetric { background: white; border-radius: 12px; padding: 10px; }
    @media (max-width: 700px) {
        .stDataFrame { font-size: 12px; }
        h1 { font-size: 28px; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _lang():
    choice = st.session_state.get("language_choice", "English")
    return "hi" if choice == "हिंदी" else "en"


def _show_warning(state):
    st.warning(tr(_lang(), "low_confidence") + ": " + tr(_lang(), "officer"))
    for warning in state.get("warnings", []):
        st.caption("• " + warning)


def home_page():
    lang = _lang()
    st.title(tr(lang, "home_title"))
    st.write(tr(lang, "home_intro"))
    st.info(tr(lang, "home_note"))

    st.subheader("4-step Python agent pipeline")
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown("**1. Assessment**\n\nResidue quantity")
    c2.markdown("**2. Options**\n\nLocal RAG + rejection")
    c3.markdown("**3. Cost & Impact**\n\nPython calculations")
    c4.markdown("**4. Action Plan**\n\nBest + backup")

    st.markdown(
        """
        **How to use**
        1. Open **Farm input** and enter all fields.
        2. Review the results and source assumptions.
        3. Open **Action plan**, approve it, and optionally save it.
        4. Open **History** to see approved plans.

        `SAMPLE` means starter demo data. The app never treats unknown demand as income.
        """
    )


def form_page():
    lang = _lang()
    st.title(tr(lang, "form_title"))
    with st.form("farm_form"):
        farmer_name = st.text_input(tr(lang, "farmer_name"))
        district = st.text_input(tr(lang, "district"))
        crop = st.selectbox(tr(lang, "crop"), ["Rice", "Wheat", "Maize", "Sugarcane", "Cotton"])
        field_area = st.text_input(tr(lang, "area"), help="Example: 2")
        expected_yield = st.text_input(
            tr(lang, "yield"), help="Example: 3 tonnes per acre"
        )
        machines = st.multiselect(
            tr(lang, "machines"),
            [
                "No machine",
                "Mulcher",
                "Rotavator",
                "Baler",
                "Transport vehicle",
                "Biogas digester",
            ],
        )
        days = st.text_input(tr(lang, "days"), help="Example: 10")
        budget = st.text_input(tr(lang, "budget"), help="Example: 5000")
        residue_type = st.selectbox(
            tr(lang, "residue_type"),
            [
                "Rice straw",
                "Wheat straw",
                "Maize stover",
                "Sugarcane trash",
                "Cotton stalk",
            ],
        )
        moisture = st.radio(tr(lang, "moisture"), ["Dry", "Wet"], horizontal=True)
        distance = st.text_input(tr(lang, "distance"), help="Example: 10")
        transport_rate = st.text_input(
            tr(lang, "transport_rate"), help="Example: 5 INR per km"
        )
        submitted = st.form_submit_button(tr(lang, "run"))

    if submitted:
        raw = {
            "farmer_name": farmer_name,
            "district": district,
            "crop": crop,
            "field_area": field_area,
            "expected_yield": expected_yield,
            "available_machines": machines,
            "days_until_sowing": days,
            "budget": budget,
            "residue_type": residue_type,
            "moisture": moisture,
            "distance": distance,
            "transport_rate": transport_rate,
        }
        progress_placeholder = st.empty()
        progress_bar = st.progress(0)
        step = {"count": 0}

        def callback(agent, message):
            step["count"] += 1
            progress_placeholder.info(f"{agent}: {message}")
            progress_bar.progress(min(step["count"] * 20, 100))

        state = Orchestrator().run(raw, callback)
        st.session_state["state"] = state
        if state["run_status"] == "complete":
            state["gemini_note"] = explain(state)
            st.session_state["target_page"] = "results"
            st.success("Assessment complete.")
            st.rerun()
        else:
            if state["missing"]:
                st.error(tr(lang, "missing") + ": " + ", ".join(state["missing"]))
            if state["invalid"]:
                st.error(tr(lang, "invalid") + ": " + ", ".join(state["invalid"]))


def results_page():
    lang = _lang()
    state = st.session_state.get("state")
    if not state or state.get("run_status") != "complete":
        st.warning(tr(lang, "no_plan"))
        return

    st.title(tr(lang, "results"))
    _show_warning(state)

    assessment = state["assessment"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Crop yield (tonnes)", assessment["crop_yield_tonnes"])
    c2.metric("Residue (tonnes)", assessment["residue_tonnes"])
    c3.metric("Residue ratio", assessment["ratio"])
    st.caption(
        f"{tr(lang, 'source')}: {assessment['source']}; "
        f"formula = {assessment['formula']}; "
        f"assumption = {assessment['assumption']}."
    )

    rows = []
    for item in state["comparisons"]:
        rows.append(
            {
                "Option": item["title"],
                "Status": item["status"],
                "Feasibility": item["feasibility"],
                "Cost (INR)": item["cost"],
                "Income (INR)": item["income"],
                "Net (INR)": item["net"],
                "Time (days)": item["time_days"],
                "Emissions avoided (tCO2e)": item["emissions_avoided"],
                "Transport (INR)": item["transport_cost"],
                "Nearby demand": item["nearby_demand"],
                "Reason": item["reason"],
            }
        )
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    chart_data = pd.DataFrame(
        [
            {"Option": item["title"], "Net (INR)": item["net"]}
            for item in state["comparisons"]
        ]
    ).set_index("Option")
    st.bar_chart(chart_data)

    st.subheader(tr(lang, "source"))
    for item in state["comparisons"]:
        with st.expander(item["title"]):
            for key, text in item["source_details"].items():
                st.write(f"**{key.title()}**: {text}")
            st.write(f"**RAG source**: {item['rag_source']}")
            st.write(f"**Feasibility reason**: {item['reason']}")

    with st.expander("Local RAG knowledge"):
        for source in state["rag_sources"]:
            st.markdown(f"**SAMPLE: {source['source']}**")
            st.write(source["text"])

    st.subheader(tr(lang, "gemini"))
    st.write(state.get("gemini_note", tr(lang, "no_api")))


def action_plan_page():
    lang = _lang()
    state = st.session_state.get("state")
    if not state or state.get("run_status") != "complete":
        st.warning(tr(lang, "no_plan"))
        return

    st.title(tr(lang, "plan"))
    _show_warning(state)
    plan = state["action_plan"]

    if plan["best"]:
        st.success(f"{tr(lang, 'best')}: {plan['best']['title']}")
        st.write(f"Feasibility: {plan['best']['feasibility']}")
        st.write(f"Net result: INR {plan['best']['net']:,.2f}")
        st.write(f"Next sowing date: {plan['next_sowing_date']}")
        st.subheader(tr(lang, "dated_steps"))
        for step in plan["best_steps"]:
            st.write(f"**{step['date']}** — {step['text']}")
    else:
        st.error(plan["message"])

    if plan["backup"]:
        st.subheader(tr(lang, "backup"))
        st.write(plan["backup"]["title"])
        st.write(f"Feasibility: {plan['backup']['feasibility']}")
        for step in plan["backup_steps"]:
            st.write(f"**{step['date']}** — {step['text']}")

    st.divider()
    approved = st.checkbox(tr(lang, "approval"))
    if st.button(tr(lang, "save")):
        if not approved:
            st.warning("Approval is required before saving.")
        else:
            try:
                save_plan(state, approved=True)
                st.success("Approved plan saved to SQLite.")
            except (PermissionError, sqlite3.Error, OSError) as error:
                st.error(f"Could not save the plan: {error}")


def history_page():
    lang = _lang()
    st.title(tr(lang, "history"))
    try:
        history = get_history()
    except (sqlite3.Error, OSError) as error:
        st.error(f"Could not read history: {error}")
        return
    if not history:
        st.info(tr(lang, "history_empty"))
        return

    summary = pd.DataFrame(
        [
            {
                "ID": item["id"],
                "Farmer": item["farmer_name"],
                "District": item["district"],
                "Crop": item["crop"],
                "Saved": item["created_at"],
            }
            for item in history
        ]
    )
    st.dataframe(summary, width="stretch", hide_index=True)
    for item in history:
        with st.expander(f"Plan {item['id']} — {item['farmer_name']}"):
            plan = item["plan"]["action_plan"]
            st.write("Best:", plan["best"]["title"] if plan["best"] else "None")
            st.write("Backup:", plan["backup"]["title"] if plan["backup"] else "None")
            st.json(item["plan"])


def main():
    # Streamlit Community Cloud stores secrets separately from a .env file.
    for key in ("GEMINI_API_KEY", "GEMINI_MODEL"):
        try:
            value = st.secrets[key]
        except (KeyError, FileNotFoundError):
            value = None
        if value:
            os.environ[key] = str(value)

    target_page = st.session_state.pop("target_page", None)
    if target_page:
        st.session_state["page_choice"] = target_page

    lang_choice = st.sidebar.radio(
        "Language / भाषा", ["English", "हिंदी"], key="language_choice"
    )
    lang = "hi" if lang_choice == "हिंदी" else "en"
    page = st.sidebar.radio(
        "Page",
        ["home", "form", "results", "plan", "history"],
        format_func=lambda key: tr(lang, key),
        key="page_choice",
    )
    st.sidebar.caption("SAMPLE starter app • Python + Streamlit")

    if page == "home":
        home_page()
    elif page == "form":
        form_page()
    elif page == "results":
        results_page()
    elif page == "plan":
        action_plan_page()
    else:
        history_page()


if __name__ == "__main__":
    main()
