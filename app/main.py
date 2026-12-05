"""Main Streamlit application — Linear / Notion-inspired AI SaaS UI."""

from __future__ import annotations

import html
import os
import sys
import tempfile
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import config
from adaptive import classroom, db, llm, metrics, retrieval_adapter, scoring
from app.dashboard import render_dashboard
from app.quiz_page import render_quiz_page
from app.visual_maps import render_visual_maps_page
from app.ui_theme import (
    HEADER_GRAPH_SVG,
    LOGO_SVG,
    UPLOAD_ILLUSTRATION_SVG,
    inject_theme_css,
    render_section_header,
    source_chip,
)

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB
NAV_PAGES = [
    ("upload", "Library"),
    ("chat", "Study chat"),
    ("tutor", "AI tutor"),
    ("visuals", "Visual maps"),
    ("dashboard", "Insights"),
]

st.set_page_config(
    page_title="Adaptive AI Learning Assistant",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded",
)
db.init_db()


@st.cache_data(ttl=15, show_spinner=False)
def _cached_library_rows() -> list[dict[str, str | int]]:
    from knowledge.store import collection  # type: ignore

    if collection.count() == 0:
        return []
    metas = collection.get(include=["metadatas"]).get("metadatas") or []
    counts: dict[str, dict[str, str | int]] = {}
    for m in metas:
        src = str((m or {}).get("source") or "unknown")
        utype = str((m or {}).get("upload_type") or "typed")
        if src not in counts:
            counts[src] = {"Document": src, "Type": utype, "Chunks": 0}
        counts[src]["Chunks"] = int(counts[src]["Chunks"]) + 1
    return list(counts.values())


def render_upload_pdf_tab() -> None:
    render_section_header(
        "Document Workspace",
        "Upload typed PDFs or PowerPoint slide decks to index them into your personal vector library.",
    )

    with st.container(border=True):
        upload_hero_html = (
            '<div class="upload-hero">'
            f'{UPLOAD_ILLUSTRATION_SVG}'
            '<div style="font-size:1rem;font-weight:600;color:#F1F5F9;margin-top:0.45rem;">'
            'Drop your study materials here'
            '</div>'
            '<div style="font-size:0.82rem;color:#94A3B8;margin-top:0.2rem;">'
            'Drag and drop or browse files'
            '</div>'
            '<div class="upload-badges">'
            '<span class="fmt-badge">PDF</span>'
            '<span class="fmt-badge">PPTX</span>'
            '<span class="fmt-badge">MAX 20 MB</span>'
            '</div>'
            '</div>'
        )
        st.markdown(upload_hero_html, unsafe_allow_html=True)

        uploaded = st.file_uploader(
            "Choose a PDF or PPTX file",
            type=["pdf", "pptx"],
            key="pdf_uploader",
            label_visibility="collapsed",
        )

        if uploaded is None:
            st.caption("No document selected yet. Indexed pages retain exact page numbers for citations.")
        elif uploaded.size == 0:
            st.error("The uploaded file is empty.")
        elif uploaded.size > MAX_UPLOAD_BYTES:
            st.error("File is too large (> 20 MB). Please upload a smaller file.")
        else:
            ext = Path(uploaded.name).suffix.upper().lstrip(".") or "FILE"
            c_meta, c_action = st.columns([2.2, 1.2])
            with c_meta:
                st.markdown(
                    f'<span class="pill pill-purple">{html.escape(ext)}</span> '
                    f'<strong>{html.escape(uploaded.name)}</strong> '
                    f'<span style="color:#94A3B8;font-size:0.82rem;">({uploaded.size / 1024:.1f} KB)</span>',
                    unsafe_allow_html=True,
                )
            with c_action:
                ingest_clicked = st.button("Ingest Document", type="primary", use_container_width=True)

            if ingest_clicked:
                with st.spinner("Parsing pages, chunking text, and storing embeddings..."):
                    with tempfile.TemporaryDirectory() as tmpdir:
                        tmp_path = os.path.join(tmpdir, uploaded.name)
                        with open(tmp_path, "wb") as f:
                            f.write(uploaded.getbuffer())
                        if config.USE_MOCK:
                            st.info(
                                "Mock mode is active. Turn off **Use Mock Notes** in the sidebar to save into Chroma."
                            )
                        else:
                            res = retrieval_adapter.ingest(tmp_path, source=uploaded.name)
                            if res.get("status") == "ok":
                                st.success(
                                    f"Indexed {res.get('saved_chunks', 0)} chunks from `{uploaded.name}`."
                                )
                                try:
                                    sample_chunks = retrieval_adapter.retrieve(uploaded.name, k=4)
                                    snippet = "\n".join(c["text"][:400] for c in sample_chunks)
                                    if snippet.strip():
                                        raw_topics = llm.call_llm(
                                            "List 5 to 8 short lowercase study topic names taught in this text, "
                                            "separated by commas only (no numbering or extra text):\n\n" + snippet,
                                            temperature=0.1,
                                            session_id="topic_extract",
                                        )
                                        extracted = [
                                            t.strip().lower()
                                            for t in raw_topics.split(",")
                                            if t.strip() and len(t.strip()) < 50
                                        ]
                                        if extracted:
                                            st.session_state["uploaded_concepts"] = extracted
                                except Exception:
                                    pass
                            else:
                                st.error(res.get("message", "Could not ingest file."))

    with st.container(border=True):
        classroom_svg = (
            '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" '
            'xmlns="http://www.w3.org/2000/svg" style="vertical-align:middle;margin-right:8px;">'
            '<rect x="2" y="4" width="20" height="16" rx="3" fill="#16A34A" stroke="#FACC15" stroke-width="1.6"/>'
            '<circle cx="12" cy="10" r="2.2" fill="#F8FAFC"/>'
            '<path d="M8 16c0-1.8 1.8-3 4-3s4 1.2 4 3" stroke="#F8FAFC" stroke-width="1.6" stroke-linecap="round"/>'
            '</svg>'
        )
        st.markdown(
            f'<div style="display:flex;align-items:center;margin-bottom:0.25rem;">'
            f'{classroom_svg}'
            f'<span style="font-size:1rem;font-weight:600;color:#F1F5F9;">Google Classroom Import</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
        st.caption("Import PDFs, Slides, and Docs directly from your Google Classroom courses to clarify doubts and generate quizzes.")
        if not classroom.has_credentials():
            st.info(
                "To connect Google Classroom, save your Desktop OAuth `credentials.json` from Google Cloud Console "
                "(Classroom API + Drive API enabled, personal Gmail added as Test User) in the project root folder."
            )
        else:
            # Handle OAuth redirect back to http://localhost:8501/?code=...
            oauth_code = st.query_params.get("code")
            if oauth_code and not classroom.is_connected():
                with st.spinner("Completing Google Classroom sign-in..."):
                    try:
                        classroom.finish_auth_with_code(str(oauth_code))
                        st.query_params.clear()
                        st.session_state["gc_courses"] = classroom.list_courses()
                        st.success("Connected to Google Classroom!")
                    except Exception as exc:
                        st.query_params.clear()
                        st.error(f"Google sign-in failed: {exc}")

            if not classroom.is_connected():
                try:
                    auth_url = classroom.get_authorization_url()
                    st.link_button("Sign in with Google Classroom", auth_url, type="primary")
                except classroom.ClassroomError as exc:
                    st.error(str(exc))
            elif st.button("Load Courses", key="gc_load_courses"):
                with st.spinner("Loading Google Classroom courses..."):
                    try:
                        courses = classroom.list_courses()
                        st.session_state["gc_courses"] = courses
                        if not courses:
                            st.warning("No active courses found in this Google Classroom account.")
                    except classroom.ClassroomError as exc:
                        st.error(str(exc))

            courses = st.session_state.get("gc_courses") or []
            if courses:
                st.markdown("**Your Active Courses**")
                st.dataframe(
                    [{"Course": c["name"], "Section": c.get("section") or "-"} for c in courses],
                    use_container_width=True,
                    hide_index=True,
                )

                course_labels = {
                    f"{c['name']}" + (f" ({c['section']})" if c.get("section") else ""): c for c in courses
                }
                c_sel, c_view = st.columns([2.5, 1.3])
                with c_sel:
                    chosen_label = st.selectbox("Select Course", options=list(course_labels.keys()), key="gc_course_select")
                with c_view:
                    st.write("")
                    view_files_clicked = st.button("View Course Files", use_container_width=True, key="gc_view_files_btn")

                chosen = course_labels[chosen_label]
                if view_files_clicked:
                    with st.spinner(f"Fetching files from {chosen['name']}..."):
                        try:
                            mats = classroom.list_course_materials(chosen["id"])
                            st.session_state["gc_materials"] = mats
                            st.session_state["gc_materials_course_id"] = chosen["id"]
                            if not mats:
                                st.info("No Drive files found in this course.")
                        except classroom.ClassroomError as exc:
                            st.error(str(exc))

                if st.session_state.get("gc_materials_course_id") == chosen["id"]:
                    mats = st.session_state.get("gc_materials") or []
                    if mats:
                        file_map = {f"{m['title']} ({m['topic']})": m for m in mats}
                        selected_labels = st.multiselect(
                            "Select only the file(s) you want to import:",
                            options=list(file_map.keys()),
                            key="gc_selected_files",
                        )
                        if st.button("Import Selected File(s)", type="primary", key="gc_import_btn"):
                            if not selected_labels:
                                st.warning("Please select at least one file to import.")
                            elif config.USE_MOCK:
                                st.info("Turn off **Use Mock Notes** in the sidebar to import into ChromaDB.")
                            else:
                                chosen_mats = [file_map[lbl] for lbl in selected_labels]
                                with st.spinner(f"Downloading and indexing {len(chosen_mats)} file(s)..."):
                                    try:
                                        summary = classroom.import_selected_materials(chosen["name"], chosen_mats)
                                        st.success(summary["message"])
                                        if summary["imported"]:
                                            st.session_state.pop("uploaded_concepts", None)
                                            st.info("Selected materials indexed! Switch to **Study chat** to clarify doubts or **AI tutor** to practice.")
                                    except classroom.ClassroomError as exc:
                                        st.error(str(exc))

    with st.container(border=True):
        st.markdown("**Uploaded Library History**")
        if config.USE_MOCK:
            st.caption("Mock mode is active (`ML_notes.pdf` sample chunks). Turn off **Use Mock Notes** to view your Chroma library.")
        else:
            try:
                rows = _cached_library_rows()
                if not rows:
                    st.caption("No documents indexed yet. Upload a PDF or PPTX above.")
                else:
                    st.dataframe(rows, use_container_width=True, hide_index=True)
            except Exception as exc:
                st.caption(f"Could not read library history: {exc}")


def render_study_chat_tab() -> None:
    col_h, col_clear = st.columns([5, 1.1])
    with col_h:
        render_section_header(
            "Study Chat",
            "Ask questions against your indexed study material with page-level source citations.",
        )
    with col_clear:
        if st.button("Clear chat", use_container_width=True):
            st.session_state["chat_messages"] = []
            st.rerun()

    if "chat_messages" not in st.session_state:
        st.session_state["chat_messages"] = [
            {
                "role": "assistant",
                "content": "Ask anything from your uploaded notes (for example: *What is gradient descent?*).",
                "sources": [],
            }
        ]

    for msg in st.session_state["chat_messages"]:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            if msg.get("sources"):
                chips = "".join(source_chip(s["source"], s["page"]) for s in msg["sources"])
                st.markdown(chips, unsafe_allow_html=True)

    question = st.chat_input("Ask a question about your notes...")
    if question:
        st.session_state["chat_messages"].append({"role": "user", "content": question, "sources": []})
        with st.chat_message("user"):
            st.write(question)

        with st.chat_message("assistant"):
            with st.spinner("Retrieving relevant passages..."):
                answer_text = ""
                sources: list[dict] = []

                raw_chunks = retrieval_adapter.retrieve(question, k=5)
                # Deduplicate identical passages across pages/sources
                seen_txt: set[str] = set()
                chunks = []
                for c in raw_chunks:
                    sig = c["text"][:120].strip()
                    if sig not in seen_txt:
                        seen_txt.add(sig)
                        chunks.append(c)

                if not chunks:
                    answer_text = "I could not find relevant information in your notes."
                else:
                    sources = [{"source": c["source"], "page": c["page"]} for c in chunks]
                    context = "\n\n".join(f"[{c['source']}, p.{c['page']}] {c['text']}" for c in chunks)
                    prompt = (
                        "Answer ONLY from this context. List ALL items/points present in the context completely, "
                        "and cite the source file and page. If the answer is not here, say so.\n\n"
                        f"Context:\n{context}\n\nQuestion: {question}"
                    )
                    try:
                        answer_text = llm.call_llm(prompt, temperature=0.1, session_id="study_chat")
                    except llm.LLMError as exc:
                        answer_text = f"Error: {exc}"

                st.write(answer_text)
                if sources:
                    chips = "".join(source_chip(s["source"], s["page"]) for s in sources)
                    st.markdown(chips, unsafe_allow_html=True)

                st.session_state["chat_messages"].append(
                    {"role": "assistant", "content": answer_text, "sources": sources}
                )


def _render_sidebar() -> str:
    with st.sidebar:
        st.markdown(
            f'<div class="sb-brand"><div class="sb-logo">{LOGO_SVG}</div>'
            '<div><div class="sb-title">Study Buddy AI</div>'
            '<div class="sb-sub">Adaptive Learning Platform</div></div></div>',
            unsafe_allow_html=True,
        )

        student_id = st.session_state.get("logged_in_user") or "arathi"
        db.add_student(student_id)
        initials = html.escape(student_id[:2].upper())

        st.markdown(
            f"""
            <div class="sb-profile">
                <div class="sb-avatar">{initials}</div>
                <div>
                    <div class="sb-profile-name">{html.escape(student_id)}</div>
                    <div class="sb-profile-role">Active Learner Profile</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        use_mock = st.toggle(
            "Use Mock Notes",
            value=config.USE_MOCK,
            help="Toggle off to use Lavanya's live Chroma database and OCR.",
        )
        config.USE_MOCK = use_mock

        dot_cls = "dot-mock" if config.USE_MOCK else "dot-live"
        mode_text = "Mock Chunks" if config.USE_MOCK else "Live Chroma"
        st.markdown(
            f"""
            <div class="sb-status">
                <div class="sb-status-row">
                    <span>Retrieval Mode</span>
                    <span><span class="{dot_cls}"></span><strong style="color:#F1F5F9;">{mode_text}</strong></span>
                </div>
                <div class="sb-status-row">
                    <span>AI Model</span>
                    <span><code>{html.escape(config.GENERATION_MODEL)}</code></span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        mastered_count = len(scoring.strong_concepts(student_id))
        weak_count = len(scoring.weak_concepts(student_id))
        cost = metrics.get_metrics_summary()

        st.markdown(
            f"""
            <div class="sb-stats-grid">
                <div class="sb-stat-tile">
                    <div class="sb-stat-label">Mastered</div>
                    <div class="sb-stat-val">{mastered_count}</div>
                </div>
                <div class="sb-stat-tile">
                    <div class="sb-stat-label">Weak</div>
                    <div class="sb-stat-val">{weak_count}</div>
                </div>
            </div>
            <div class="sb-cost-tile">
                <span style="font-size:0.75rem;color:#94A3B8;">Total AI Spend</span>
                <span style="font-family:'JetBrains Mono',monospace;font-size:0.84rem;font-weight:600;color:#F1F5F9;">
                    ${cost['total_cost_usd']:.5f}
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.write("")
        if st.button("Sign out", key="logout_btn", use_container_width=True):
            st.session_state.pop("logged_in_user", None)
            st.rerun()

    return student_id


def _render_navigation() -> str:
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "upload"

    return st.radio(
        "Workspace navigation",
        options=[key for key, _ in NAV_PAGES],
        format_func=lambda key: next(label for page, label in NAV_PAGES if page == key),
        horizontal=True,
        label_visibility="collapsed",
        key="active_page",
    )


def _render_demo_login() -> None:
    _, col_mid, _ = st.columns([0.55, 2.2, 0.55])
    with col_mid:
        st.write("")
        st.markdown(
            f'<div class="sb-brand" style="justify-content:center;border-bottom:none;margin-bottom:0.75rem;">'
            f'<div class="sb-logo" style="width:44px;height:44px;">{LOGO_SVG}</div>'
            '<div><div class="sb-title" style="font-size:1.55rem;">Study Buddy AI</div>'
            '<div class="sb-sub" style="font-size:0.84rem;">NxtFrontier AI · Buildathon Demo</div></div></div>',
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            st.markdown(
                '<div style="text-align:center;margin:0.4rem 0 1.1rem 0;">'
                '<div style="font-size:1.45rem;font-weight:700;color:#F1F5F9;">Sign in to your workspace</div>'
                '<div style="font-size:0.94rem;color:#94A3B8;margin-top:0.25rem;">'
                'Adaptive AI Learning Assistant — Demo Access</div></div>',
                unsafe_allow_html=True,
            )
            with st.form("demo_login_form"):
                demo_id = st.text_input("Student ID / Name", value="arathi", placeholder="e.g. arathi")
                demo_pw = st.text_input("Demo Passcode", value="demo123", type="password")
                login_btn = st.form_submit_button("Sign In to Workspace", type="primary", use_container_width=True)

            if login_btn:
                clean_id = (demo_id or "").strip().lower()
                if not clean_id or not (demo_pw or "").strip():
                    st.error("Please enter both a Student ID and Demo Passcode.")
                else:
                    db.add_student(clean_id)
                    st.session_state["logged_in_user"] = clean_id
                    st.rerun()

            if st.button("1-Click Demo Login (Arathi)", use_container_width=True):
                db.add_student("arathi")
                st.session_state["logged_in_user"] = "arathi"
                st.rerun()


def main() -> None:
    inject_theme_css()

    if not st.session_state.get("logged_in_user"):
        # Handle OAuth redirect seamlessly even if returning from Google Classroom login
        if st.query_params.get("code"):
            st.session_state["logged_in_user"] = "arathi"
        else:
            _render_demo_login()
            return

    student_id = _render_sidebar()

    st.markdown(
        '<div class="app-header">'
        '<div>'
        '<div class="app-eyebrow"><span class="eyebrow-spark">✦</span> YOUR PERSONAL LEARNING AGENT</div>'
        '<h1 class="app-title">Learn with clarity.</h1>'
        f'<p class="app-subtitle">Welcome back, <strong>{html.escape(student_id)}</strong>. '
        'Your notes, AI tutor, and next best step — all in one focused workspace.</p>'
        '</div>'
        '<div class="hero-agent">'
        f'{HEADER_GRAPH_SVG}'
        '<div class="hero-agent-caption"><span class="hero-agent-dot"></span>'
        '<span><strong>ADAPTIVE AGENT</strong><small>Grounded in your study library</small></span></div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    active_page = _render_navigation()
    if active_page == "upload":
        render_upload_pdf_tab()
    elif active_page == "chat":
        render_study_chat_tab()
    elif active_page == "tutor":
        render_quiz_page(student_id)
    elif active_page == "visuals":
        render_visual_maps_page()
    elif active_page == "dashboard":
        render_dashboard(student_id)


if __name__ == "__main__":
    main()
