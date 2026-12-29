"""Streamlit UI for the crop residue circular economy system."""

from pathlib import Path
import os
import sqlite3

import pandas as pd
import streamlit as st

from agents import Orchestrator
from db import get_history, save_plan
from gemini import explain
from i18n import localize, tr


st.set_page_config(
    page_title="Khet Chakra — Crop Residue Circular Economy",
    page_icon="🌱",
    layout="wide",
)

st.markdown(
    """
    <style>
    :root {
        --ink: #17251f;
        --muted: #52645b;
        --green-dark: #0b3b2a;
        --line: #dbe7df;
    }
    html, body, .stApp {
        background: #f4f7f2 !important;
        color: var(--ink) !important;
    }
    [data-testid="stAppViewContainer"] {
        background: radial-gradient(circle at 85% 0%, #d8f2e2 0, #f4f7f2 32%, #f4f7f2 100%) !important;
        color: var(--ink) !important;
    }
    [data-testid="stAppViewContainer"] p,
    [data-testid="stAppViewContainer"] li,
    [data-testid="stAppViewContainer"] label,
    [data-testid="stAppViewContainer"] code {
        color: var(--ink) !important;
    }
    [data-testid="stAppViewContainer"] h1,
    [data-testid="stAppViewContainer"] h2,
    [data-testid="stAppViewContainer"] h3 {
        color: var(--green-dark) !important;
        font-weight: 750;
        letter-spacing: -0.02em;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #12372a 0%, #0b2a20 100%) !important;
        border-right: 1px solid rgba(255,255,255,.12);
    }
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] span {
        color: #f7fffb !important;
    }
    [data-testid="stSidebar"] [role="radio"] {
        border-color: #b8d6c8 !important;
    }
    [data-testid="stForm"] {
        background: #ffffff;
        border: 1px solid var(--line);
        border-radius: 22px;
        padding: 28px;
        box-shadow: 0 16px 45px rgba(33, 65, 50, .10);
    }
    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid var(--line);
        border-radius: 18px;
        padding: 18px;
        box-shadow: 0 10px 28px rgba(33, 65, 50, .08);
    }
    [data-testid="stMetricLabel"] p,
    [data-testid="stMetricValue"] {
        color: var(--ink) !important;
    }
    header[data-testid="stHeader"] {
        display: none;
    }
    [data-testid="stToolbar"] {
        visibility: hidden;
    }
    footer {
        visibility: hidden;
    }
    .stButton > button {
        background: linear-gradient(135deg, #207a49, #0f5a35);
        color: #ffffff !important;
        border: none;
        border-radius: 12px;
        padding: 0.65rem 1.15rem;
        font-weight: 700;
        box-shadow: 0 8px 20px rgba(23, 107, 53, .22);
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #259357, #176b35);
        box-shadow: 0 10px 26px rgba(23, 107, 53, .30);
    }
    [data-testid="stDataFrame"],
    [data-testid="stTable"] {
        background: #ffffff;
        border: 1px solid var(--line);
        border-radius: 16px;
        overflow: hidden;
        box-shadow: 0 10px 28px rgba(33, 65, 50, .08);
    }
    [data-testid="stExpander"] {
        background: #ffffff;
        border: 1px solid var(--line);
        border-radius: 14px;
    }
    .hero {
        background: linear-gradient(120deg, #0d3b2a 0%, #176b35 55%, #31a267 100%);
        border-radius: 26px;
        padding: 34px 38px;
        margin: 8px 0 28px 0;
        box-shadow: 0 22px 55px rgba(16, 73, 48, .20);
    }
    .hero h1,
    .hero p,
    .hero span {
        color: #ffffff !important;
    }
    .hero h1 {
        font-size: clamp(2rem, 4vw, 3.2rem);
        margin: 8px 0 12px 0;
    }
    .hero p {
        font-size: 1.08rem;
        max-width: 760px;
        margin: 0;
        opacity: .92;
    }
    .hero-kicker {
        display: inline-block;
        background: rgba(255,255,255,.16);
        border: 1px solid rgba(255,255,255,.25);
        border-radius: 999px;
        padding: 6px 12px;
        font-size: .78rem;
        font-weight: 750;
        letter-spacing: .08em;
        text-transform: uppercase;
    }
    .pipeline-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 14px;
        margin: 10px 0 24px 0;
    }
    .pipeline-card {
        background: #ffffff;
        border: 1px solid var(--line);
        border-radius: 18px;
        padding: 20px;
        min-height: 138px;
        box-shadow: 0 10px 28px rgba(33, 65, 50, .08);
    }
    .pipeline-card strong {
        color: var(--green-dark) !important;
        display: block;
        margin-bottom: 8px;
        font-size: 1.05rem;
    }
    .pipeline-card span {
        color: var(--muted) !important;
        line-height: 1.45;
    }
    .decision-card {
        background: linear-gradient(135deg, #ffffff 0%, #eef8f1 100%);
        border: 1px solid #bddbc8;
        border-radius: 22px;
        padding: 26px;
        margin: 18px 0 24px 0;
        box-shadow: 0 16px 45px rgba(33, 65, 50, .12);
    }
    .decision-card .eyebrow {
        color: #176b35 !important;
        font-size: .78rem;
        font-weight: 800;
        letter-spacing: .08em;
        text-transform: uppercase;
    }
    .decision-card h2 {
        margin: 8px 0 10px 0;
        font-size: clamp(1.7rem, 3vw, 2.35rem);
    }
    .decision-card p {
        color: #33463c !important;
        max-width: 760px;
        margin-bottom: 18px;
    }
    .decision-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 10px;
    }
    .decision-stat {
        background: #ffffff;
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: 12px 14px;
    }
    .decision-stat strong,
    .decision-stat span {
        display: block;
    }
    .decision-stat strong {
        color: #176b35 !important;
        font-size: 1.15rem;
    }
    .decision-stat span {
        color: #52645b !important;
        font-size: .82rem;
    }
    @media (max-width: 700px) {
        .stDataFrame { font-size: 12px; }
        h1 { font-size: 28px; }
        [data-testid="stForm"] { padding: 18px; border-radius: 16px; }
        .hero { padding: 26px 22px; border-radius: 20px; }
        .pipeline-grid { grid-template-columns: 1fr; }
        .pipeline-card { min-height: auto; }
        .decision-grid { grid-template-columns: 1fr; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _lang():
    choice = st.session_state.get("language_choice", "English")
    return "hi" if choice == "हिंदी" else "en"


def _l(value):
    return localize(_lang(), value)


def _seed_defaults(force=False):
    defaults = {
        "wizard_step": 1,
        "farmer_name": "Ravi Kumar",
        "district": "Demo District",
        "crop": "Rice",
        "residue_source_choice": "Field residue",
        "field_area": "2",
        "expected_yield": "3",
        "actual_residue_tonnes": "4",
        "residue_type_field": "Rice straw",
        "residue_type_processing": "Rice husk",
        "reuse_methods": ["Fodder", "Household fuel"],
        "already_reused_tonnes": "3",
        "available_machines": ["Mulcher", "Baler", "Transport vehicle"],
        "days_until_sowing": "100",
        "budget": "100000",
        "moisture": "Dry",
        "distance": "10",
        "transport_rate": "5",
        "local_contact": "",
    }
    for key, value in defaults.items():
        if force or key not in st.session_state:
            st.session_state[key] = value


def _show_warning(state):
    st.warning(tr(_lang(), "low_confidence") + ": " + tr(_lang(), "officer"))
    for warning in state.get("warnings", []):
        st.caption("• " + _l(warning))


def _farmer_action_toolkit(state):
    """Turn the calculation into something a farmer can use immediately."""
    lang = _lang()
    info = state["input"]
    assessment = state["assessment"]
    plan = state["action_plan"]
    best = plan.get("best")
    backup = plan.get("backup")
    best_title = _l(best["title"]) if best else tr(lang, "best_none")
    backup_title = _l(backup["title"]) if backup else tr(lang, "best_none")
    contact = str(info.get("local_contact") or "").strip()

    st.subheader(tr(lang, "farmer_toolkit"))
    st.caption(tr(lang, "toolkit_intro"))
    readiness = 0
    if best:
        readiness += 40
    if best and best.get("demand_known"):
        readiness += 20
    if contact:
        readiness += 25
    if best and best.get("cost", 0) <= info.get("budget", 0):
        readiness += 15
    readiness = min(readiness, 100)
    ready_col, contact_col = st.columns([1, 2])
    with ready_col:
        st.metric(tr(lang, "action_readiness"), f"{readiness}%")
        st.progress(readiness / 100, text=tr(lang, "action_readiness_note", score=readiness))
    with contact_col:
        st.info(
            f"{tr(lang, 'contact_status')}: "
            f"{contact if contact else tr(lang, 'no_contact')}"
        )

    message = "\n".join(
        [
            tr(lang, "message_greeting"),
            f"{tr(lang, 'message_residue')} {assessment['surplus_tonnes']:,.2f} {_l('tonnes')}.",
            f"{tr(lang, 'message_crop')} {_l(info['crop'])}; {tr(lang, 'message_type')} {_l(info['residue_type'])}; {tr(lang, 'message_moisture')} {_l(info['moisture'])}.",
            f"{tr(lang, 'message_need')} {best_title}; {tr(lang, 'message_backup')} {backup_title}.",
            f"{tr(lang, 'message_ask')}",
            f"{tr(lang, 'message_farmer')} {info.get('farmer_name') or tr(lang, 'farmer_name')}.",
        ]
    )
    st.text_area(tr(lang, "copy_message"), value=message, height=180, key="farmer_action_message")
    download_col, csv_col = st.columns(2)
    with download_col:
        st.download_button(
            tr(lang, "download_message"),
            data=message,
            file_name="khet_chakra_farmer_message.txt",
            mime="text/plain",
            key="download_farmer_message",
            width="stretch",
        )
    with csv_col:
        rows = [
            {
                tr(lang, "Option"): _l(item["title"]),
                tr(lang, "usefulness"): item["usefulness"],
                tr(lang, "Status"): _l(item["status"]),
                tr(lang, "cost_label"): item["cost"],
                tr(lang, "income_label"): item["income"],
                tr(lang, "net_label"): item["net"],
                tr(lang, "time_label"): item["time_days"],
            }
            for item in sorted(state.get("comparisons", []), key=lambda item: item["usefulness"], reverse=True)
        ]
        csv_data = pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            tr(lang, "download_comparison"),
            data=csv_data,
            file_name="khet_chakra_comparison.csv",
            mime="text/csv",
            key="download_comparison_csv",
            width="stretch",
        )

    with st.expander(tr(lang, "questions_to_ask"), expanded=True):
        for index, question in enumerate(
            [
                tr(lang, "ask_acceptance"),
                tr(lang, "ask_price"),
                tr(lang, "ask_pickup"),
                tr(lang, "ask_safety"),
            ],
            start=1,
        ):
            st.checkbox(question, key=f"action_check_{index}")


def home_page():
    lang = _lang()
    st.markdown(
        f"""
        <section class="hero">
          <span class="hero-kicker">{_l("Local farm decision tool")}</span>
          <h1>{tr(lang, "home_title")}</h1>
          <p>{tr(lang, "home_intro")}</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f"""
        <div class="pipeline-grid">
          <div class="pipeline-card"><strong>1. {_l("Assessment")}</strong><span>{_l("Estimate residue quantity with a stated ratio.")}</span></div>
          <div class="pipeline-card"><strong>2. {_l("Options")}</strong><span>{_l("Retrieve local knowledge and reject unsuitable choices.")}</span></div>
          <div class="pipeline-card"><strong>3. {_l("Cost & Impact")}</strong><span>{_l("Calculate cost, income, net result, time, and emissions.")}</span></div>
          <div class="pipeline-card"><strong>4. {_l("Action Plan")}</strong><span>{_l("Choose the best option, backup, and dated steps.")}</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.subheader(_l("Possible residue uses"))
    st.caption(_l("The assessment checks these uses against your residue, budget, time, machines, and local demand."))
    st.markdown(
        f"""
        <div class="pipeline-grid">
          <div class="pipeline-card"><strong>♻️ {_l("Composting")}</strong><span>{_l("Convert residue into soil-improving compost.")}</span></div>
          <div class="pipeline-card"><strong>🌱 {_l("Mulching / in-field use")}</strong><span>{_l("Keep suitable residue in the field to protect soil.")}</span></div>
          <div class="pipeline-card"><strong>🐄 {_l("Fodder use")}</strong><span>{_l("Use suitable dry residue as livestock fodder.")}</span></div>
          <div class="pipeline-card"><strong>🍄 {_l("Mushroom farming")}</strong><span>{_l("Use suitable straw as a mushroom-growing material.")}</span></div>
          <div class="pipeline-card"><strong>🔥 {_l("Biogas")}</strong><span>{_l("Use suitable wet residue in an approved digester.")}</span></div>
          <div class="pipeline-card"><strong>🚚 {_l("Biomass sale")}</strong><span>{_l("Send accepted residue to a confirmed biomass user.")}</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"""
        **{_l("A useful 60-second check")}**
        1. {_l("Tell us what residue is available.")}
        2. {_l("Tell us what is already reused.")}
        3. {_l("Get one clear next action for the true surplus.")}
        """
    )
    c1, c2 = st.columns(2)
    if c1.button(tr(lang, "start_check"), width="stretch"):
        _seed_defaults()
        st.session_state["wizard_step"] = 1
        st.session_state["target_page"] = "form"
        st.rerun()
    if c2.button(tr(lang, "try_demo"), width="stretch"):
        _seed_defaults(force=True)
        st.session_state["wizard_step"] = 1
        st.session_state["target_page"] = "form"
        st.rerun()


def form_page():
    lang = _lang()
    _seed_defaults()
    st.title(tr(lang, "form_title"))
    step = st.session_state.get("wizard_step", 1)
    st.progress(step / 3)
    st.caption(tr(lang, "step_progress", step=step))

    if step == 1:
        st.subheader(tr(lang, "residue_question"))
        source_choice = st.radio(
            tr(lang, "residue_source"),
            [_l("Field residue"), _l("Processing residue")],
            key="residue_source_choice",
            horizontal=True,
        )
        residue_source = (
            "Field residue"
            if source_choice == _l("Field residue")
            else "Processing residue"
        )
        st.selectbox(
            tr(lang, "crop"),
            ["Rice", "Wheat", "Maize", "Sugarcane", "Cotton"],
            format_func=_l,
            key="crop",
        )
        if residue_source == "Field residue":
            st.selectbox(
                tr(lang, "residue_type"),
                [
                    "Rice straw",
                    "Wheat straw",
                    "Maize stover",
                    "Sugarcane trash",
                    "Cotton stalk",
                ],
                format_func=_l,
                key="residue_type_field",
            )
            st.text_input(tr(lang, "area"), key="field_area", help=_l("Example: 2"))
            st.text_input(
                tr(lang, "yield"),
                key="expected_yield",
                help=_l("Example: 3 tonnes per acre"),
            )
        else:
            st.selectbox(
                tr(lang, "residue_type"),
                [
                    "Rice bran",
                    "Rice husk",
                    "Oilcake",
                    "Bagasse",
                    "Other processing residue",
                ],
                format_func=_l,
                key="residue_type_processing",
            )
            st.text_input(
                tr(lang, "actual_residue"),
                key="actual_residue_tonnes",
                help=_l("Example: 4 tonnes of rice husk or bran"),
            )
        if st.button(tr(lang, "next_reuse"), width="stretch"):
            st.session_state["wizard_step"] = 2
            st.rerun()

    elif step == 2:
        st.subheader(tr(lang, "reuse_question"))
        st.text_input(tr(lang, "farmer_name"), key="farmer_name")
        st.text_input(tr(lang, "district"), key="district")
        st.multiselect(
            tr(lang, "reuse_methods"),
            [
                "Fodder",
                "Household fuel",
                "Compost",
                "Sold",
                "Animal bedding",
                "Other",
            ],
            format_func=_l,
            key="reuse_methods",
        )
        st.text_input(
            tr(lang, "already_reused"),
            key="already_reused_tonnes",
            help=_l("Tonnes already used or sold; enter 0 if none."),
        )
        c1, c2 = st.columns(2)
        if c1.button(tr(lang, "back"), width="stretch"):
            st.session_state["wizard_step"] = 1
            st.rerun()
        if c2.button(tr(lang, "next_limits"), width="stretch"):
            st.session_state["wizard_step"] = 3
            st.rerun()

    else:
        st.subheader(tr(lang, "limits_question"))
        st.text_input(
            tr(lang, "days"), key="days_until_sowing", help=_l("Example: 10")
        )
        st.text_input(tr(lang, "budget"), key="budget", help=_l("Example: 5000"))
        st.radio(
            tr(lang, "moisture"),
            ["Dry", "Wet"],
            format_func=_l,
            key="moisture",
            horizontal=True,
        )
        st.multiselect(
            tr(lang, "machines"),
            [
                "No machine",
                "Mulcher",
                "Rotavator",
                "Baler",
                "Transport vehicle",
                "Biogas digester",
            ],
            format_func=_l,
            key="available_machines",
        )
        st.text_input(
            tr(lang, "distance"),
            key="distance",
            help=_l("Example: 10"),
        )
        st.text_input(
            tr(lang, "transport_rate"),
            key="transport_rate",
            help=_l("Example: 5 INR per km"),
        )
        st.text_input(
            tr(lang, "known_contact"),
            key="local_contact",
            help=tr(lang, "known_contact_help"),
        )
        c1, c2 = st.columns(2)
        if c1.button(tr(lang, "back"), width="stretch"):
            st.session_state["wizard_step"] = 2
            st.rerun()
        if c2.button(tr(lang, "run"), width="stretch"):
            source = st.session_state["residue_source_choice"]
            residue_source = (
                "Field residue"
                if source == tr(lang, "field_residue")
                else "Processing residue"
            )
            residue_type = (
                st.session_state["residue_type_field"]
                if residue_source == "Field residue"
                else st.session_state["residue_type_processing"]
            )
            raw = {
                "farmer_name": st.session_state["farmer_name"],
                "district": st.session_state["district"],
                "crop": st.session_state["crop"],
                "residue_source": residue_source,
                "field_area": (
                    st.session_state["field_area"]
                    if residue_source == "Field residue"
                    else None
                ),
                "expected_yield": (
                    st.session_state["expected_yield"]
                    if residue_source == "Field residue"
                    else None
                ),
                "actual_residue_tonnes": (
                    st.session_state["actual_residue_tonnes"]
                    if residue_source == "Processing residue"
                    else None
                ),
                "available_machines": st.session_state["available_machines"],
                "days_until_sowing": st.session_state["days_until_sowing"],
                "budget": st.session_state["budget"],
                "residue_type": residue_type,
                "reuse_methods": st.session_state["reuse_methods"],
                "already_reused_tonnes": st.session_state[
                    "already_reused_tonnes"
                ],
                "moisture": st.session_state["moisture"],
                "distance": st.session_state["distance"],
                "transport_rate": st.session_state["transport_rate"],
                "local_contact": st.session_state.get("local_contact", ""),
            }
            progress_placeholder = st.empty()
            progress_bar = st.progress(0)
            step_count = {"count": 0}

            def callback(agent, message):
                step_count["count"] += 1
                progress_placeholder.info(f"{_l(agent)}: {_l(message)}")
                progress_bar.progress(min(step_count["count"] * 20, 100))

            state = Orchestrator().run(raw, callback)
            st.session_state["state"] = state
            if state["run_status"] == "complete":
                state["gemini_note"] = explain(state, language=lang)
                st.session_state["target_page"] = "results"
                st.success(tr(lang, "assessment_complete"))
                st.rerun()
            else:
                if state["missing"]:
                    st.error(
                        tr(lang, "missing") + ": " + ", ".join(_l(item) for item in state["missing"])
                    )
                if state["invalid"]:
                    st.error(
                        tr(lang, "invalid") + ": " + ", ".join(_l(item) for item in state["invalid"])
                    )


def results_page():
    lang = _lang()
    state = st.session_state.get("state")
    if not state or state.get("run_status") != "complete":
        st.warning(tr(lang, "no_plan"))
        return

    st.title(tr(lang, "results"))
    _show_warning(state)

    assessment = state["assessment"]
    st.info(
        "**" + tr(
            lang,
            "true_surplus_note",
            total=f"{assessment['residue_tonnes']:,.2f}",
            reused=f"{assessment['already_reused_tonnes']:,.2f}",
            surplus=f"{assessment['surplus_tonnes']:,.2f}",
        ) + "**"
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Total residue (tonnes)", assessment["residue_tonnes"])
    c2.metric("Already reused (tonnes)", assessment["already_reused_tonnes"])
    c3.metric("True surplus (tonnes)", assessment["surplus_tonnes"])
    st.caption(
        f"{tr(lang, 'source')}: {_l(assessment['source'])}; "
        f"{_l('Formula')} = {_l(assessment['formula'])}; "
        f"{_l('Assumption')} = {_l(assessment['assumption'])}."
    )

    plan = state["action_plan"]
    best = plan["best"]
    if best:
        first_step = plan["best_steps"][0] if plan["best_steps"] else None
        first_step_text = (
            _l(first_step["text"]) if first_step else _l("Ask an agriculture officer.")
        )
        st.markdown(
            f"""
            <section class="decision-card">
              <span class="eyebrow">{tr(lang, "do_this_next")}</span>
              <h2>{_l(best["title"])}</h2>
              <p>{_l(best["reason"])} {_l("Today")}: {first_step_text}</p>
              <div class="decision-grid">
                <div class="decision-stat"><strong>₹ {best["net"]:,.0f}</strong><span>{tr(lang, "net_result")}</span></div>
                <div class="decision-stat"><strong>{best["time_days"]} {_l("days")}</strong><span>{_l("Time needed")}</span></div>
                <div class="decision-stat"><strong>{_l(best["nearby_demand"])}</strong><span>{tr(lang, "nearby_demand")}</span></div>
              </div>
            </section>
            """,
            unsafe_allow_html=True,
        )
        st.success(f"{tr(lang, 'farmer_action')}: {_l(plan['today_action'])}")
        st.warning(f"{tr(lang, 'before_spending')}: {_l(plan['before_spending'])}")
        if plan["backup"]:
            st.info(
                f"{tr(lang, 'backup_prefix')}: {_l(plan['backup']['title'])} — "
                f"{_l(plan['backup']['reason'])}"
            )
        c1, c2 = st.columns(2)
        if c1.button(tr(lang, "open_plan"), width="stretch"):
            st.session_state["target_page"] = "plan"
            st.rerun()
        if c2.button(tr(lang, "start_another"), width="stretch"):
            st.session_state["wizard_step"] = 1
            st.session_state["target_page"] = "form"
            st.rerun()

    if state["comparisons"]:
        st.subheader(tr(lang, "all_options"))
        st.caption(
            tr(lang, "score_note")
        )
        with st.expander(tr(lang, "score_how")):
            st.write(tr(lang, "score_basis"))
        ranked = sorted(
            state["comparisons"],
            key=lambda item: item["usefulness"],
            reverse=True,
        )
        for rank, item in enumerate(ranked, start=1):
            score = item["usefulness"]
            with st.container(border=True):
                heading, score_col = st.columns([4, 1])
                with heading:
                    st.markdown(f"### {rank}. {_l(item['title'])}")
                    status_text = f"{_l(item['status'])} · {_l(item['feasibility'])}"
                    st.caption(status_text)
                with score_col:
                    st.metric(tr(lang, "usefulness"), f"{score}%")
                st.progress(
                    score / 100,
                    text=tr(lang, "practical_usefulness", score=score),
                )
                detail_cols = st.columns(5)
                detail_cols[0].metric(tr(lang, "cost_label"), f"₹ {item['cost']:,.0f}")
                detail_cols[1].metric(tr(lang, "income_label"), f"₹ {item['income']:,.0f}")
                detail_cols[2].metric(tr(lang, "net_label"), f"₹ {item['net']:,.0f}")
                detail_cols[3].metric(tr(lang, "time_label"), f"{item['time_days']} {_l('days')}")
                detail_cols[4].metric(
                    tr(lang, "emissions_label"),
                    f"{item['emissions_avoided']} {_l('tonnes')}",
                )
                if item["status"] == "Rejected":
                    st.error(f"{tr(lang, 'not_practical')}: {_l(item['reason'])}")
                else:
                    st.info(_l(item["reason"]))
                st.caption(f"{tr(lang, 'nearby_demand')}: {_l(item['nearby_demand'])}")

        with st.expander(tr(lang, "detail_table")):
            rows = [
                {
                    tr(lang, "Option"): _l(item["title"]),
                    f"{tr(lang, 'usefulness')} (%)": item["usefulness"],
                    tr(lang, "Status"): _l(item["status"]),
                    tr(lang, "feasibility"): _l(item["feasibility"]),
                    f"{tr(lang, 'cost_label')} (₹)": item["cost"],
                    f"{tr(lang, 'income_label')} (₹)": item["income"],
                    tr(lang, "net_label"): item["net"],
                    f"{tr(lang, 'time_label')} ({_l('days')})": item["time_days"],
                    tr(lang, "emissions_label"): item["emissions_avoided"],
                    f"{tr(lang, 'Transport')} (₹)": item["transport_cost"],
                    tr(lang, "nearby_demand"): _l(item["nearby_demand"]),
                    tr(lang, "Reason"): _l(item["reason"]),
                }
                for item in ranked
            ]
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
            chart_data = pd.DataFrame(
                [
                {tr(lang, "Option"): _l(item["title"]), f"{tr(lang, 'usefulness')} (%)": item["usefulness"]}
                    for item in ranked
                ]
            ).set_index(tr(lang, "Option"))
            st.bar_chart(chart_data)
    else:
        st.info(tr(lang, "No surplus residue remains after existing reuse. No new option is needed."))
        st.success(_l(plan["today_action"]))

    _farmer_action_toolkit(state)

    st.subheader(tr(lang, "source"))
    for item in state["comparisons"]:
        with st.expander(_l(item["title"])):
            for key, text in item["source_details"].items():
                st.write(f"**{_l(key.title())}**: {_l(text)}")
            st.write(f"**{_l('RAG source')}**: {_l(item['rag_source'])}")
            st.write(f"**{_l('Feasibility reason')}**: {_l(item['reason'])}")

    with st.expander(tr(lang, "local_rag")):
        for source in state["rag_sources"]:
            st.markdown(f"**{_l('SAMPLE')}: {source['source']}**")
            if lang == "hi":
                st.write("यह ज्ञान सामग्री मूल स्रोत भाषा में है; कृषि अधिकारी से स्थानीय पुष्टि करें।")
            else:
                st.write(source["text"])

    st.subheader(tr(lang, "gemini"))
    st.write(_l(state.get("gemini_note", tr(lang, "no_api"))))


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
        st.success(f"{tr(lang, 'best')}: {_l(plan['best']['title'])}")
        st.write(f"{tr(lang, 'feasibility')}: {_l(plan['best']['feasibility'])}")
        st.write(f"{tr(lang, 'net_result')}: ₹ {plan['best']['net']:,.2f}")
        st.write(f"{tr(lang, 'next_sowing')}: {plan['next_sowing_date']}")
        st.subheader(tr(lang, "dated_steps"))
        for step in plan["best_steps"]:
            st.write(f"**{step['date']}** — {_l(step['text'])}")
    else:
        st.error(_l(plan["message"]))

    if plan["backup"]:
        st.subheader(tr(lang, "backup"))
        st.write(_l(plan["backup"]["title"]))
        st.write(f"{tr(lang, 'feasibility')}: {_l(plan['backup']['feasibility'])}")
        for step in plan["backup_steps"]:
            st.write(f"**{step['date']}** — {_l(step['text'])}")

    st.divider()
    approved = st.checkbox(tr(lang, "approval"))
    if st.button(tr(lang, "save")):
        if not approved:
            st.warning(tr(lang, "approval_required"))
        else:
            try:
                save_plan(state, approved=True)
                st.success(tr(lang, "saved_sqlite"))
            except (PermissionError, sqlite3.Error, OSError) as error:
                st.error(tr(lang, "save_failed", error=error))


def history_page():
    lang = _lang()
    st.title(tr(lang, "history"))
    try:
        history = get_history()
    except (sqlite3.Error, OSError) as error:
        st.error(tr(lang, "read_failed", error=error))
        return
    if not history:
        st.info(tr(lang, "history_empty"))
        return

    summary = pd.DataFrame(
        [
            {
                "ID": item["id"],
                tr(lang, "farmer_name"): item["farmer_name"],
                tr(lang, "district"): item["district"],
                tr(lang, "crop"): _l(item["crop"]),
                tr(lang, "saved_label"): item["created_at"],
            }
            for item in history
        ]
    )
    st.dataframe(summary, width="stretch", hide_index=True)
    for item in history:
        with st.expander(f"{tr(lang, 'plan')} {item['id']} — {item['farmer_name']}"):
            plan = item["plan"]["action_plan"]
            st.write(
                f"{tr(lang, 'best')}: "
                f"{_l(plan['best']['title']) if plan['best'] else tr(lang, 'best_none')}"
            )
            st.write(
                f"{tr(lang, 'backup_prefix')}: "
                f"{_l(plan['backup']['title']) if plan['backup'] else tr(lang, 'best_none')}"
            )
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

    st.markdown(f"### {tr(_lang(), 'website_controls')}")
    control_lang, control_page = st.columns([1, 2])
    lang_choice = control_lang.radio(
        "Language / भाषा", ["English", "हिंदी"], key="language_choice"
    )
    lang = "hi" if lang_choice == "हिंदी" else "en"
    page = control_page.radio(
        tr(lang, "page_label"),
        ["home", "form", "results", "plan", "history"],
        format_func=lambda key: tr(lang, key),
        key="page_choice",
        horizontal=True,
    )
    st.sidebar.caption(_l("SAMPLE starter app • Python + Streamlit"))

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
