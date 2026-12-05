"""Visual Learning Maps (Flowcharts, Mindmaps, Prerequisite Maps) using Mermaid.js."""

from __future__ import annotations

import html
import re

import streamlit as st
import streamlit.components.v1 as components

import config
from adaptive import llm, retrieval_adapter
from app.ui_theme import render_section_header, source_chip


def _clean_mermaid(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:mermaid)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _render_mermaid_html(diagram_code: str, height: int = 460) -> None:
    escaped = html.escape(diagram_code)
    html_doc = (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        '<style>'
        'body { margin: 0; padding: 16px; background: #121620; color: #F1F5F9; '
        'font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; '
        'display: flex; justify-content: center; align-items: center; min-height: 380px; }'
        '.mermaid { width: 100%; text-align: center; }'
        '</style>'
        '<script type="module">'
        'import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";'
        'mermaid.initialize({ startOnLoad: true, theme: "dark", '
        'themeVariables: { primaryColor: "#1e293b", primaryTextColor: "#f8fafc", '
        'primaryBorderColor: "#6366f1", lineColor: "#38bdf8", secondaryColor: "#171c28", '
        'tertiaryColor: "#0f172a" } });'
        '</script></head>'
        f'<body><div class="mermaid">{escaped}</div></body></html>'
    )
    components.html(html_doc, height=height, scrolling=True)


def render_visual_maps_page() -> None:
    render_section_header(
        "Visual Study Maps",
        "Turn your uploaded notes into clear flowcharts, mindmaps, and prerequisite maps for faster revision.",
    )

    with st.container(border=True):
        c1, c2, c3 = st.columns([2.2, 1.4, 1.2])
        with c1:
            topic = st.text_input(
                "Topic or concept from your notes",
                value="",
                placeholder="e.g. fuzzy logic, gradient descent, membership function",
                key="visual_map_topic",
            )
        with c2:
            map_type = st.selectbox(
                "Diagram Type",
                options=[
                    "Flowchart (Step-by-step)",
                    "Mindmap (Concept branches)",
                    "Prerequisite Map (Learning order)",
                ],
                key="visual_map_type",
            )
        with c3:
            st.write("")
            gen_clicked = st.button("Generate Visual Map", type="primary", use_container_width=True)

    if gen_clicked:
        if not topic.strip():
            st.warning("Please enter a topic from your notes.")
            return

        if config.USE_MOCK:
            st.caption("Showing diagram from **Mock Notes**. Turn off **Use Mock Notes** in the sidebar to use your uploaded PDFs.")

        chunks = retrieval_adapter.retrieve(topic.strip(), k=config.TOP_K)
        if not chunks:
            st.error(f"No notes found for '{topic}'. Upload a PDF or turn on Mock Notes.")
            return

        ctx = "\n\n".join(f"[{c['source']}, p.{c['page']}] {c['text']}" for c in chunks)
        if map_type.startswith("Flowchart"):
            diagram_rule = (
                "Generate a Mermaid `flowchart TD` diagram showing the step-by-step process. "
                "Quote all node labels like A[\"Step 1: ...\"] and keep labels short (3-6 words)."
            )
        elif map_type.startswith("Mindmap"):
            diagram_rule = (
                "Generate a Mermaid `mindmap` diagram with a root node and 3-5 branches of subtopics, "
                "key terms, and examples. Keep labels short without special brackets."
            )
        else:
            diagram_rule = (
                "Generate a Mermaid `flowchart LR` diagram showing prerequisites on the left leading to "
                f"'{topic.strip()}' and advanced applications on the right. Quote node labels like A[\"Basics\"]."
            )

        prompt = (
            f"Use ONLY the notes below. {diagram_rule}\n"
            "Return ONLY valid Mermaid code (no prose, no markdown fences if possible).\n\n"
            f"Notes:\n{ctx}"
        )

        with st.spinner("Generating visual diagram from your notes..."):
            try:
                raw = llm.call_llm(prompt, model=config.GENERATION_MODEL, temperature=0.2, session_id="visual_map")
                code = _clean_mermaid(raw)
                st.session_state["visual_map_code"] = code
                st.session_state["visual_map_sources"] = [
                    {"source": c["source"], "page": c["page"]} for c in chunks
                ]
            except llm.LLMError as exc:
                st.error(f"Could not generate diagram: {exc}")

    code = st.session_state.get("visual_map_code")
    if code:
        with st.container(border=True):
            _render_mermaid_html(code, height=460)
            srcs = st.session_state.get("visual_map_sources") or []
            if srcs:
                chips = "".join(source_chip(s["source"], s["page"]) for s in srcs)
                st.markdown(chips, unsafe_allow_html=True)
            with st.expander("View Mermaid Code", expanded=False):
                st.code(code, language="mermaid")
