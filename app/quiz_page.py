"""Interactive Quiz & Adaptive Tutor Studio — Linear / Notion-inspired UI."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import streamlit as st

import config
from adaptive import agent, db, llm, quiz, retrieval_adapter, scoring
from app.ui_theme import difficulty_badge, render_section_header, source_chip


@st.cache_data(ttl=60, show_spinner=False)
def _extract_chroma_concepts() -> list[str]:
    concepts: set[str] = set()
    try:
        from knowledge.store import collection  # type: ignore

        if collection.count() == 0:
            return []
        res = collection.get(include=["metadatas", "documents"])
        metas = res.get("metadatas") or []
        docs = res.get("documents") or []

        for m in metas:
            raw = (m or {}).get("concepts", "")
            for c in str(raw).split("|"):
                if c.strip():
                    concepts.add(c.strip().lower())

        if not concepts and docs:
            snippet = "\n".join(str(d)[:350] for d in docs[:6] if d)
            try:
                raw_topics = llm.call_llm(
                    "List 5 to 8 short lowercase study topic names taught in this text, "
                    "separated by commas only:\n\n" + snippet,
                    temperature=0.1,
                    session_id="topic_extract",
                )
                for part in raw_topics.replace("\n", ",").split(","):
                    cleaned = part.strip(" -•*0123456789.").lower()
                    if cleaned and len(cleaned) < 50:
                        concepts.add(cleaned)
            except Exception:
                pass

        if not concepts:
            for m in metas:
                src = str((m or {}).get("source") or "")
                stem = Path(src).stem.replace("_", " ").replace("-", " ").strip().lower()
                if stem:
                    concepts.add(stem)
    except Exception:
        pass
    return sorted(concepts)


def _known_concepts() -> list[str]:
    concepts: set[str] = set()
    if not config.USE_MOCK:
        for c in st.session_state.get("uploaded_concepts", []):
            if str(c).strip():
                concepts.add(str(c).strip().lower())
        if not concepts:
            extracted = _extract_chroma_concepts()
            if extracted:
                st.session_state["uploaded_concepts"] = extracted
                concepts.update(extracted)

    if not concepts:
        fake_path = Path(__file__).resolve().parent.parent / "data" / "fake_chunks.json"
        if fake_path.exists():
            with fake_path.open("r", encoding="utf-8") as f:
                for ch in json.load(f):
                    for c in ch.get("concepts", []):
                        concepts.add(str(c).lower())
    return sorted(concepts) or ["derivatives", "loss function", "gradient descent"]


def render_ocr_review_box() -> None:
    """Phase 2 Review Box: side-by-side photo preview + editable transcription + Save."""
    render_section_header(
        "Handwritten Notes Studio",
        "Upload a photo of handwritten notes, verify or edit the OCR transcript, and save it to your library.",
    )

    with st.container(border=True):
        col_img, col_txt = st.columns([1, 1.45])
        with col_img:
            uploaded = st.file_uploader(
                "Upload handwritten note photo",
                type=["jpg", "jpeg", "png", "webp"],
                key="ocr_photo_uploader",
            )
            if uploaded is not None:
                st.image(uploaded, caption=uploaded.name, use_container_width=True)
                if st.button("Extract Handwriting (OCR)", use_container_width=True):
                    suffix = Path(uploaded.name).suffix.lower()
                    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                        tmp.write(uploaded.getbuffer())
                        tmp_path = tmp.name
                    try:
                        with st.spinner("Transcribing handwritten notes..."):
                            ocr_res = retrieval_adapter.ocr_image(tmp_path)
                        if ocr_res.get("error"):
                            st.error(ocr_res["error"])
                        else:
                            st.session_state["ocr_text"] = ocr_res.get("text", "")
                            st.session_state["ocr_source"] = uploaded.name
                            st.success("Transcription complete. Review on the right before saving.")
                    finally:
                        if os.path.exists(tmp_path):
                            os.remove(tmp_path)
            else:
                st.caption("Accepted formats: JPG, JPEG, PNG, WEBP.")

        with col_txt:
            default_text = st.session_state.get(
                "ocr_text",
                "Gradient descent updates parameters: theta = theta - alpha * grad(L).",
            )
            edited = st.text_area("Review & fix OCR transcript", value=default_text, height=195)
            if st.button("Save Corrected Notes", type="primary"):
                if not edited.strip():
                    st.warning("Please enter some text before saving.")
                    return
                res = retrieval_adapter.ingest(
                    edited,
                    upload_type="handwritten",
                    source=st.session_state.get("ocr_source", "handwritten_notes.txt"),
                )
                if res.get("status") == "ok":
                    st.success("Corrected notes saved via ingest().")
                elif res.get("status") == "mock":
                    st.info(res.get("message", "Saved in mock mode."))
                else:
                    st.error(res.get("message", "Could not save notes."))


def render_quick_quiz(student_id: str) -> None:
    """Quick single-question quiz (short or MCQ) with instant grading."""
    render_section_header("Quick Practice Quiz", "Generate one grounded question on any concept.")
    concepts = _known_concepts()
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        concept = st.selectbox("Concept", options=concepts, key="quick_quiz_concept")
    with c2:
        qtype = st.selectbox("Format", options=["short", "mcq"], key="quick_quiz_type")
    with c3:
        current_score = db.get_mastery(student_id, concept)
        diff = scoring.get_difficulty(current_score if current_score is not None else config.START_SCORE)
        st.markdown(f"<br>Difficulty: {difficulty_badge(diff)}", unsafe_allow_html=True)

    if st.button("Generate Question", type="primary"):
        with st.spinner("Generating grounded question..."):
            q = quiz.generate_question(concept, difficulty=diff, qtype=qtype, session_id="quick_quiz")
        if "error" in q:
            st.error(q["error"])
            if config.USE_MOCK:
                st.info("Tip: Turn **off** `Use Mock Notes` in the sidebar to generate questions from your uploaded PDFs.")
        else:
            st.session_state["current_quiz_question"] = q
            st.session_state.pop("last_quiz_result", None)

    q = st.session_state.get("current_quiz_question")
    if q:
        with st.container(border=True):
            st.markdown(
                f"**{q['concept'].title()}** &nbsp; {difficulty_badge(q['difficulty'])} "
                f'<span class="pill pill-purple">{q["type"].upper()}</span>',
                unsafe_allow_html=True,
            )
            st.markdown(f"#### {q['question']}")
            st.markdown(
                f"{source_chip(q['source'], q['page'])} "
                f'<span class="source-chip">{q["source_chunk_id"]}</span>',
                unsafe_allow_html=True,
            )

            if q["type"] == "mcq" and q.get("options"):
                ans = st.radio("Select an option:", options=q["options"], key=f"radio_{q['q_id']}")
            else:
                ans = st.text_area("Your answer", key=f"text_{q['q_id']}", height=95)

            if st.button("Submit Answer", key=f"btn_{q['q_id']}", type="primary"):
                with st.spinner("Grading..."):
                    result = scoring.process_answer(student_id, q, ans or "", session_id="quick_quiz")
                st.session_state["last_quiz_result"] = result

    res = st.session_state.get("last_quiz_result")
    if res:
        g = res["grade"]
        if g["correct"]:
            st.success(
                f"Correct · Score {g['score']:.2f} · Mastery {res['old_score']:.2f} -> {res['new_score']:.2f} "
                f"(Next: {res['next_difficulty']})\n\n{g['feedback']}"
            )
        else:
            st.warning(
                f"Needs review ({g['mistake_type']}) · Score {g['score']:.2f} · "
                f"Mastery {res['old_score']:.2f} -> {res['new_score']:.2f} (Next: {res['next_difficulty']})\n\n"
                f"{g['feedback']}"
            )


def render_adaptive_tutor(student_id: str) -> None:
    """Step 7 LangGraph Adaptive Tutor in a split 2-column studio layout."""
    render_section_header(
        "Adaptive Tutor Studio",
        "LangGraph agent that adjusts difficulty and revisits weak prerequisites automatically.",
    )
    concepts = _known_concepts()

    with st.container(border=True):
        col_sel, col_custom, col_btn = st.columns([2, 1.6, 1.2])
        with col_sel:
            selected = st.selectbox("Target concept", options=concepts, key="agent_target_concept")
        with col_custom:
            custom_topic = st.text_input(
                "Or type topic from your PDF",
                value="",
                placeholder="e.g. RAG, Chroma, OCR",
                key="agent_custom_topic",
            )
        with col_btn:
            st.write("")
            start_clicked = st.button("Start Adaptive Session", type="primary", use_container_width=True)

    target_topic = custom_topic.strip().lower() or selected

    if start_clicked:
        with st.spinner("Initializing LangGraph session..."):
            state = agent.start_session(student_id, target_topic, target_concepts=[target_topic])
        st.session_state["agent_state"] = state

    state = st.session_state.get("agent_state")
    if not state:
        st.info("Select a target concept above and click **Start Adaptive Session** to begin.")
        return

    current_concept = state.get("current_concept", "-")
    current_score = db.get_mastery(student_id, current_concept)
    score_val = float(current_score) if current_score is not None else config.START_SCORE

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Active Topic", current_concept.title())
    m2.metric("Mastery Score", f"{score_val:.2f}")
    m3.metric("Agent Step", f"{state.get('step_count', 0)} / {config.MAX_AGENT_STEPS}")
    m4.metric("Difficulty", str(state.get("difficulty", "medium")).title())

    st.progress(min(1.0, max(0.0, score_val)), text=f"Mastery on '{current_concept}': {score_val:.2f} (Goal > 0.70)")

    col_main, col_side = st.columns([1.65, 1])

    with col_main:
        if state.get("status") in {"completed", "stopped_max_steps", "stopped_human", "error"}:
            if state.get("status") == "completed":
                st.balloons()
            st.success("Adaptive session finished. Open **Progress Dashboard** to inspect your updated revision plan.")
        else:
            q = state.get("question")
            if q:
                with st.container(border=True):
                    st.markdown(
                        f'{difficulty_badge(q["difficulty"])} <span class="pill pill-purple">ADAPTIVE QUESTION</span>',
                        unsafe_allow_html=True,
                    )
                    st.markdown(f"#### {q['question']}")
                    st.markdown(
                        f"{source_chip(q['source'], q['page'])} "
                        f'<span class="source-chip">{q["source_chunk_id"]}</span>',
                        unsafe_allow_html=True,
                    )
                    ans = st.text_area("Your reply", key=f"agent_ans_{state.get('step_count')}_{q['q_id']}", height=110)

                    b1, b2 = st.columns([3, 1.1])
                    with b1:
                        if st.button(
                            "Submit Reply",
                            key=f"agent_sub_{state.get('step_count')}_{q['q_id']}",
                            type="primary",
                            use_container_width=True,
                        ):
                            with st.spinner("Grading and planning next step..."):
                                new_state = agent.submit_answer(state, ans or "")
                            st.session_state["agent_state"] = new_state
                            st.session_state["last_why"] = new_state.get("why", "")
                            st.rerun()
                    with b2:
                        if st.button(
                            "End Session",
                            key=f"agent_quit_{state.get('step_count')}_{q['q_id']}",
                            use_container_width=True,
                        ):
                            new_state = agent.submit_answer(state, "quit")
                            st.session_state["agent_state"] = new_state
                            st.rerun()

    with col_side:
        with st.container(border=True):
            st.markdown("**Agent Reasoning (`why`)**")
            if state.get("why"):
                st.info(state["why"])
                st.session_state["last_why"] = state["why"]
            else:
                st.caption("Decision reasoning will appear after each turn.")

        if state.get("explanation"):
            with st.container(border=True):
                st.markdown("**Note Refresher**")
                st.write(state["explanation"])
                srcs = state.get("explanation_sources") or []
                if srcs:
                    chips = "".join(source_chip(s["source"], s["page"]) for s in srcs)
                    st.markdown(chips, unsafe_allow_html=True)

        history = state.get("history") or []
        if history:
            with st.expander(f"Session Timeline ({len(history)} steps)", expanded=False):
                for h in history:
                    status_lbl = "PASS" if h["correct"] else "MISS"
                    st.write(
                        f"**Step {h['step']}** · `{h['concept']}` ({h['difficulty']}) · **{status_lbl}** "
                        f"· Score {h['score']:.2f} -> Mastery `{h['mastery_after']:.2f}`"
                    )


def _available_sources() -> list[str]:
    if config.USE_MOCK:
        return ["ML_notes.pdf (Mock)"]
    try:
        from knowledge.store import collection  # type: ignore

        if collection.count() > 0:
            metas = collection.get(include=["metadatas"]).get("metadatas") or []
            sources = sorted({str((m or {}).get("source") or "") for m in metas if (m or {}).get("source")})
            if sources:
                return sources
    except Exception:
        pass
    return ["All Indexed Notes"]


def _sample_chunks_for_source(source_name: str, limit: int = 8) -> list[dict]:
    if config.USE_MOCK:
        return retrieval_adapter.retrieve("gradient descent derivatives loss function", k=limit, use_mock=True)
    try:
        from knowledge.store import collection  # type: ignore

        if collection.count() > 0:
            res = collection.get(
                where={"source": source_name} if source_name != "All Indexed Notes" else None,
                include=["documents", "metadatas"],
            )
            ids = res.get("ids") or []
            docs = res.get("documents") or []
            metas = res.get("metadatas") or []
            chunks = []
            step = max(1, len(ids) // limit)
            for cid, text, meta in list(zip(ids, docs, metas))[::step][:limit]:
                m = dict(meta or {})
                chunks.append(
                    {
                        "chunk_id": cid,
                        "text": text,
                        "source": m.get("source", source_name),
                        "page": int(m.get("page", 1)),
                    }
                )
            if chunks:
                return chunks
    except Exception:
        pass
    return retrieval_adapter.retrieve(source_name, k=limit)


def _generate_ten_questions(source_name: str, qtype: str) -> list[dict] | str:
    chunks = _sample_chunks_for_source(source_name, limit=8)
    if not chunks:
        return "No chunks found for the selected PDF. Please ingest a PDF first."

    chunk_map = {c["chunk_id"]: c for c in chunks}
    ctx = "\n\n".join(f"[{c['chunk_id']}] (source: {c['source']}, page: {c['page']})\n{c['text']}" for c in chunks)
    type_rule = (
        'All 10 questions must be MCQ with 4 options (["A) ...", "B) ...", "C) ...", "D) ..."]) and "answer" matching one option.'
        if qtype == "mcq"
        else 'All 10 questions must be short-answer with "options": [] and a concise reference "answer".'
    )
    prompt = (
        "Use ONLY the context below. Return ONLY a JSON object with a single key \"questions\" containing "
        "a list of EXACTLY 10 diverse quiz questions covering different pages/concepts.\n"
        f"{type_rule}\n\n"
        f"Context:\n{ctx}\n\n"
        "Required JSON format:\n"
        "{\n"
        '  "questions": [\n'
        "    {\n"
        '      "q_id": "q_1",\n'
        '      "concept": "short topic name",\n'
        '      "difficulty": "easy | medium | hard",\n'
        f'      "type": "{qtype}",\n'
        '      "question": "...",\n'
        '      "options": [],\n'
        '      "answer": "...",\n'
        '      "explanation": "Short explanation from the note",\n'
        '      "source_chunk_id": "exact chunk_id from context"\n'
        "    }\n"
        "  ]\n"
        "}"
    )
    try:
        raw = llm.call_llm(prompt, model=config.GENERATION_MODEL, temperature=0.2, session_id="full_quiz_10")
        parsed = quiz._parse_json_strict(raw)
        items = parsed.get("questions") if isinstance(parsed, dict) else None
        if not isinstance(items, list) or not items:
            return "Could not parse 10 questions from AI response. Please try again."

        out = []
        for idx, item in enumerate(items[:10], start=1):
            cid = str(item.get("source_chunk_id", "")).strip()
            ch = chunk_map.get(cid) or chunks[idx % len(chunks)]
            out.append(
                {
                    "q_id": str(item.get("q_id") or f"fq_{idx}"),
                    "concept": str(item.get("concept") or "general").strip().lower(),
                    "difficulty": str(item.get("difficulty") or "medium").strip().lower(),
                    "type": qtype,
                    "question": str(item.get("question") or "").strip(),
                    "options": item.get("options") if qtype == "mcq" else [],
                    "answer": str(item.get("answer") or "").strip(),
                    "explanation": str(item.get("explanation") or "").strip(),
                    "source": ch["source"],
                    "page": ch["page"],
                    "source_chunk_id": ch["chunk_id"],
                }
            )
        return [q for q in out if q["question"] and q["answer"]]
    except Exception as exc:
        return f"Failed to generate 10-question quiz: {exc}"


def render_full_pdf_quiz(student_id: str) -> None:
    """Full 10-question quiz generated from any selected PDF."""
    render_section_header(
        "Full 10-Question PDF Quiz",
        "Generate a complete 10-question test across an entire uploaded PDF in one click.",
    )
    sources = _available_sources()
    c1, c2, c3 = st.columns([2.2, 1, 1.3])
    with c1:
        selected_source = st.selectbox("Select PDF / Source", options=sources, key="full_quiz_source")
    with c2:
        qtype = st.selectbox("Format", options=["mcq", "short"], key="full_quiz_type")
    with c3:
        st.write("")
        gen_clicked = st.button("Generate 10-Question Quiz", type="primary", use_container_width=True)

    if gen_clicked:
        with st.spinner("Generating 10 grounded questions across your PDF..."):
            res = _generate_ten_questions(selected_source, qtype)
        if isinstance(res, str):
            st.error(res)
        else:
            st.session_state["full_quiz_questions"] = res
            st.session_state.pop("full_quiz_results", None)

    questions = st.session_state.get("full_quiz_questions") or []
    if not questions:
        return

    with st.form("full_quiz_form"):
        answers: list[str] = []
        for idx, q in enumerate(questions, start=1):
            with st.container(border=True):
                st.markdown(
                    f"**Question {idx} of {len(questions)}** &nbsp; {difficulty_badge(q['difficulty'])} "
                    f'<span class="pill pill-purple">{q["concept"].title()}</span>',
                    unsafe_allow_html=True,
                )
                st.write(q["question"])
                st.markdown(source_chip(q["source"], q["page"]), unsafe_allow_html=True)
                if q["type"] == "mcq" and q.get("options"):
                    ans = st.radio("Choose one:", options=q["options"], key=f"fq_ans_{idx}_{q['q_id']}")
                else:
                    ans = st.text_input("Your answer:", key=f"fq_ans_{idx}_{q['q_id']}")
                answers.append(ans or "")

        submitted = st.form_submit_button("Grade Full Quiz", type="primary", use_container_width=True)

    if submitted:
        with st.spinner("Grading all 10 answers and updating mastery..."):
            results = []
            for q, ans in zip(questions, answers):
                results.append(scoring.process_answer(student_id, q, ans, session_id="full_quiz_10"))
            st.session_state["full_quiz_results"] = results

    results = st.session_state.get("full_quiz_results")
    if results:
        total_correct = sum(1 for r in results if r["grade"]["correct"])
        st.success(f"**Final Score: {total_correct} / {len(results)}** ({round(total_correct / len(results) * 100)}%)")
        for idx, (q, r) in enumerate(zip(questions, results), start=1):
            g = r["grade"]
            status = "PASS" if g["correct"] else "MISS"
            with st.expander(f"Q{idx}: {status} (Score {g['score']:.2f}) — {q['concept'].title()}"):
                st.write(f"**Correct Answer:** {q['answer']}")
                st.write(f"**Feedback:** {g['feedback']}")


def render_quiz_page(student_id: str) -> None:
    render_adaptive_tutor(student_id)
    st.divider()
    render_full_pdf_quiz(student_id)
    st.divider()
    with st.expander("Quick Practice Quiz (Single Question)", expanded=False):
        render_quick_quiz(student_id)
    st.divider()
    render_ocr_review_box()
