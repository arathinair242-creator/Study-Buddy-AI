"""Progress & Cost Analytics Dashboard — Linear / SaaS Analytics UI."""

from __future__ import annotations

import html
import streamlit as st

import config
from adaptive import db, metrics, retrieval_adapter, scoring
from app.ui_theme import render_section_header


def render_dashboard(student_id: str) -> None:
    render_section_header(
        "Progress & Cost Analytics",
        "Concept mastery distribution, prerequisite gaps, personalised revision order, and AI spend.",
    )

    all_mastery = db.get_all_mastery(student_id)
    weak = scoring.weak_concepts(student_id)
    strong = scoring.strong_concepts(student_id)
    history = db.get_history(student_id, limit=50)
    cost = metrics.get_metrics_summary()

    # 1. Overall progress & KPI row
    avg_mastery = sum(float(r["score"]) for r in all_mastery) / len(all_mastery) if all_mastery else 0.0
    total_attempts = len(history)
    correct_attempts = sum(1 for h in history if h["correct"])
    accuracy = round((correct_attempts / total_attempts) * 100, 1) if total_attempts else 0.0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Quiz Accuracy", f"{accuracy}%", f"{correct_attempts}/{total_attempts} correct")
    c2.metric("Tokens / Call", f"{cost['tokens_per_call']}")
    c3.metric("Avg Latency", f"{cost['avg_response_seconds']:.2f} s")
    c4.metric("Avg Cost / Session", f"${cost['avg_cost_per_session_usd']:.5f}")

    with st.container(border=True):
        st.markdown("**Overall Mastery**")
        st.progress(min(1.0, max(0.0, avg_mastery)), text=f"Average mastery across tracked concepts: {avg_mastery:.2f}")

    # 2. Analytics split: Chart (left) + Topic Breakdown (right)
    col_chart, col_topics = st.columns([1.3, 1])

    with col_chart:
        with st.container(border=True):
            st.markdown("**Mastery Score per Concept**")
            if all_mastery:
                chart_data = {r["concept"]: float(r["score"]) for r in all_mastery}
                st.bar_chart(chart_data, color="#6366F1")
            else:
                st.info("Complete a quiz to populate your mastery chart.")

    with col_topics:
        with st.container(border=True):
            st.markdown("**Strong Topics (> 0.7)**")
            if not strong:
                st.caption("No concepts above 0.7 yet.")
            else:
                for item in strong:
                    st.success(f"**{item['concept'].title()}** · `{float(item['score']):.2f}`")

        with st.container(border=True):
            st.markdown("**Weak Topics (< 0.4) & Missing Prerequisites**")
            if not weak:
                st.caption("No weak topics detected.")
            else:
                for item in weak:
                    prereqs = retrieval_adapter.get_prereqs(item["concept"])
                    weak_prereqs = [
                        p
                        for p in prereqs
                        if (db.get_mastery(student_id, p) or config.START_SCORE) < config.EASY_BELOW
                    ]
                    prereq_str = ", ".join(weak_prereqs) if weak_prereqs else ("None weak" if prereqs else "None")
                    st.error(
                        f"**{item['concept'].title()}** (`{float(item['score']):.2f}`) · Missing prereqs: {prereq_str}"
                    )

    # 3. Personalised revision plan
    with st.container(border=True):
        st.markdown("**Personalised Revision Plan**")
        plan: list[tuple[str, str]] = []
        seen: set[str] = set()
        for item in weak:  # already sorted ascending by score
            c = item["concept"]
            for p in retrieval_adapter.get_prereqs(c):
                if p not in seen:
                    p_score = db.get_mastery(student_id, p)
                    if p_score is None or p_score < config.HARD_ABOVE:
                        seen.add(p)
                        plan.append((p, f"Prerequisite for '{c}'"))
            if c not in seen:
                seen.add(c)
                plan.append((c, f"Weak topic (score {float(item['score']):.2f})"))

        if not plan:
            st.info("Complete a quiz to generate your personalised revision plan.")
        else:
            for idx, (topic, reason) in enumerate(plan, start=1):
                st.markdown(
                    f'<div class="plan-row">'
                    f'<span><strong>{idx}. {html.escape(topic.title())}</strong></span>'
                    f'<span style="color:#94A3B8;font-size:0.82rem;">{html.escape(reason)}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            st.success(f"**Recommended Next Topic:** {plan[0][0].title()}")

        if st.session_state.get("last_why"):
            st.info(f"**Latest Agent Reasoning (`why`):** {st.session_state['last_why']}")

    # 4. Quiz history table
    with st.container(border=True):
        st.markdown("**Quiz History**")
        if not history:
            st.info("No quiz attempts recorded yet.")
        else:
            st.dataframe(
                [
                    {
                        "Concept": h["concept"],
                        "Question": h["question"],
                        "Result": "PASS" if h["correct"] else "MISS",
                        "Score": h["score"],
                        "Mistake Type": h["mistake_type"] or "-",
                        "Timestamp": h["timestamp"],
                    }
                    for h in history
                ],
                use_container_width=True,
            )
