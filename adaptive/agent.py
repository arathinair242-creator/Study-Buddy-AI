"""LangGraph adaptive agent (Step 7) with exact nodes, decision rules, stop rules, and DB persistence."""

from __future__ import annotations

import uuid
from typing import Any, Optional, TypedDict

import config
from adaptive import db, grader, llm, quiz, retrieval_adapter, scoring

try:
    from langgraph.graph import END, StateGraph

    HAS_LANGGRAPH = True
except ImportError:  # pragma: no cover
    END = "__end__"
    StateGraph = None
    HAS_LANGGRAPH = False


class AgentState(TypedDict, total=False):
    session_id: str
    student_id: str
    target_concepts: list[str]
    current_concept: str
    difficulty: str
    step_count: int
    question: Optional[dict[str, Any]]
    student_answer: Optional[str]
    grade: Optional[dict[str, Any]]
    prereq_queue: list[str]
    why: str
    status: str  # "need_answer" | "completed" | "stopped_max_steps" | "stopped_human" | "error"
    history: list[dict[str, Any]]
    explanation: str
    explanation_sources: list[dict[str, Any]]
    empty_count: int
    last_prereq: str
    prereq_streak: int
    use_mock: Optional[bool]
    db_path: Optional[str]


def _get_score(student_id: str, concept: str, db_path: Optional[str] = None) -> float:
    val = db.get_mastery(student_id, concept, db_path=db_path)
    return float(val) if val is not None else config.START_SCORE


def _all_targets_mastered(student_id: str, targets: list[str], db_path: Optional[str] = None) -> bool:
    if not targets:
        return False
    return all(_get_score(student_id, t, db_path=db_path) > config.HARD_ABOVE for t in targets)


def _explain_from_notes(
    concept: str,
    *,
    session_id: str = "",
    use_mock: Optional[bool] = None,
    db_path: Optional[str] = None,
) -> tuple[str, list[dict[str, Any]]]:
    chunks = retrieval_adapter.retrieve(concept, concept=concept, k=config.TOP_K, use_mock=use_mock)
    if not chunks:
        return (f"No notes found for '{concept}'. Review your class material before trying again.", [])
    sources = [{"chunk_id": c["chunk_id"], "source": c["source"], "page": c["page"]} for c in chunks]
    ctx = "\n\n".join(f"[{c['source']} p.{c['page']}] {c['text']}" for c in chunks)
    prompt = f"Use ONLY these notes to explain '{concept}' clearly in 2-3 sentences.\n\n{ctx}"
    try:
        text = llm.call_llm(prompt, model=config.GENERATION_MODEL, temperature=0.2, session_id=session_id, db_path=db_path)
        return text, sources
    except llm.LLMError:
        top = chunks[0]
        return f"From {top['source']} (Page {top['page']}): {top['text']}", sources


# --- LangGraph Nodes ---

def pick_topic(state: AgentState) -> AgentState:
    """Choose the weakest or next concept to study."""
    db_path = state.get("db_path")
    student_id = state["student_id"]
    step_count = int(state.get("step_count", 0))
    if step_count >= config.MAX_AGENT_STEPS:
        return {
            "status": "stopped_max_steps",
            "why": f"Stopped because step_count reached MAX_AGENT_STEPS ({config.MAX_AGENT_STEPS}).",
        }

    targets = state.get("target_concepts") or [state.get("current_concept", "gradient descent")]
    if _all_targets_mastered(student_id, targets, db_path=db_path):
        return {
            "status": "completed",
            "why": "Goal reached: all target concepts are above 0.7.",
        }

    queue = list(state.get("prereq_queue") or [])
    if queue:
        chosen = queue.pop(0)
        score = _get_score(student_id, chosen, db_path=db_path)
        return {
            "current_concept": chosen,
            "prereq_queue": queue,
            "difficulty": scoring.get_difficulty(score),
            "why": state.get("why") or f"Revising prerequisite '{chosen}' (score {score:.2f}).",
        }

    # Pick weakest target concept not yet > HARD_ABOVE
    current = state.get("current_concept")
    if current and _get_score(student_id, current, db_path=db_path) <= config.HARD_ABOVE:
        chosen = current
    else:
        unmastered = [t for t in targets if _get_score(student_id, t, db_path=db_path) <= config.HARD_ABOVE]
        chosen = min(unmastered, key=lambda c: _get_score(student_id, c, db_path=db_path))

    score = _get_score(student_id, chosen, db_path=db_path)
    return {
        "current_concept": chosen,
        "difficulty": scoring.get_difficulty(score),
        "why": state.get("why") or f"Practicing '{chosen}' at {scoring.get_difficulty(score)} difficulty (score {score:.2f}).",
    }


def make_question(state: AgentState) -> AgentState:
    """Generate a question for current_concept and difficulty."""
    if state.get("status") in {"completed", "stopped_max_steps", "stopped_human", "error"}:
        return {}

    q = quiz.generate_question(
        concept=state["current_concept"],
        difficulty=state.get("difficulty", "medium"),
        qtype="short",
        session_id=state.get("session_id", ""),
        use_mock=state.get("use_mock"),
        db_path=state.get("db_path"),
    )
    if "error" in q:
        return {
            "status": "error",
            "why": f"Error generating question: {q['error']}",
        }
    return {
        "question": q,
        "student_answer": None,
        "grade": None,
        "status": "need_answer",
    }


def wait_for_answer(state: AgentState) -> AgentState:
    """Pause point for human-in-the-loop answer."""
    return {"status": "need_answer"}


def grade_node(state: AgentState) -> AgentState:
    """Grade student_answer against the current question."""
    ans = (state.get("student_answer") or "").strip()
    if ans.lower() in {"quit", "exit", "stop"}:
        return {
            "status": "stopped_human",
            "why": "Session ended by student request.",
        }

    empty_count = int(state.get("empty_count", 0))
    if not ans:
        empty_count += 1
        if empty_count >= 2:
            return {
                "empty_count": empty_count,
                "status": "stopped_human",
                "why": "Paused because no answer was provided twice in a row.",
            }
    else:
        empty_count = 0

    q = state.get("question") or {}
    g = grader.grade_answer(
        question=q.get("question", ""),
        correct_answer=q.get("answer", ""),
        student_answer=ans,
        qtype=q.get("type", "short"),
        session_id=state.get("session_id", ""),
        db_path=state.get("db_path"),
    )
    return {"grade": g, "empty_count": empty_count}


def update_node(state: AgentState) -> AgentState:
    """Save attempt, update mastery score, and increment step_count."""
    if state.get("status") in {"stopped_human", "error"}:
        return {}

    db_path = state.get("db_path")
    student_id = state["student_id"]
    concept = state["current_concept"]
    q = state.get("question") or {}
    g = state.get("grade") or {"correct": False, "score": 0.0, "mistake_type": None, "feedback": ""}

    db.add_student(student_id, db_path=db_path)
    db.save_attempt(
        student_id=student_id,
        concept=concept,
        q_id=q.get("q_id", "q_agent"),
        question=q.get("question", ""),
        student_answer=state.get("student_answer") or "",
        correct=bool(g["correct"]),
        score=float(g["score"]),
        mistake_type=g.get("mistake_type"),
        db_path=db_path,
    )

    old_score = _get_score(student_id, concept, db_path=db_path)
    new_score = scoring.compute_new_score(old_score, bool(g["correct"]))
    db.set_mastery(student_id, concept, new_score, db_path=db_path)

    step_count = int(state.get("step_count", 0)) + 1
    history = list(state.get("history") or [])
    history.append(
        {
            "step": step_count,
            "concept": concept,
            "difficulty": state.get("difficulty", "medium"),
            "question": q.get("question", ""),
            "student_answer": state.get("student_answer") or "",
            "correct": bool(g["correct"]),
            "score": float(g["score"]),
            "mistake_type": g.get("mistake_type"),
            "feedback": g.get("feedback", ""),
            "mastery_after": new_score,
        }
    )

    return {
        "step_count": step_count,
        "difficulty": scoring.get_difficulty(new_score),
        "history": history,
    }


def check_prereqs(state: AgentState) -> str:
    """Decision router after grading (returns next node name)."""
    if state.get("status") in {"stopped_human", "error"}:
        return END
    if int(state.get("step_count", 0)) >= config.MAX_AGENT_STEPS:
        return "stop_max"

    student_id = state["student_id"]
    concept = state["current_concept"]
    db_path = state.get("db_path")
    g = state.get("grade") or {}
    score = _get_score(student_id, concept, db_path=db_path)

    if not g.get("correct", False):
        prereqs = retrieval_adapter.get_prereqs(concept, use_mock=state.get("use_mock"))
        weak_prereq = None
        for p in prereqs:
            p_score = _get_score(student_id, p, db_path=db_path)
            if p_score < config.EASY_BELOW:
                # Never allow the same prerequisite to be asked more than 2 times in a row
                if p == state.get("last_prereq") and int(state.get("prereq_streak", 0)) >= 2:
                    continue
                weak_prereq = p
                break
        if weak_prereq:
            return "explain_prereq"
        return "reexplain"

    if score > config.HARD_ABOVE:
        return "advance"

    # Right + score <= 0.7 -> same topic, next question
    return "same_topic"


def explain_prereq(state: AgentState) -> AgentState:
    """Explain weak prerequisite from notes and queue an easier question on it."""
    db_path = state.get("db_path")
    student_id = state["student_id"]
    concept = state["current_concept"]
    prereqs = retrieval_adapter.get_prereqs(concept, use_mock=state.get("use_mock"))

    weak_p = None
    weak_p_score = config.EASY_BELOW
    for p in prereqs:
        p_score = _get_score(student_id, p, db_path=db_path)
        if p_score < config.EASY_BELOW:
            if p == state.get("last_prereq") and int(state.get("prereq_streak", 0)) >= 2:
                continue
            weak_p = p
            weak_p_score = p_score
            break

    if not weak_p:
        return reexplain(state)

    streak = int(state.get("prereq_streak", 0)) + 1 if weak_p == state.get("last_prereq") else 1
    expl, srcs = _explain_from_notes(
        weak_p,
        session_id=state.get("session_id", ""),
        use_mock=state.get("use_mock"),
        db_path=db_path,
    )
    why_msg = (
        f"You struggled with {concept} because {weak_p} is weak (score {weak_p_score:.2f}). "
        f"Let's revise {weak_p} first."
    )
    queue = list(state.get("prereq_queue") or [])
    if concept not in queue:
        queue.append(concept)

    return {
        "current_concept": weak_p,
        "difficulty": "easy",
        "prereq_queue": queue,
        "last_prereq": weak_p,
        "prereq_streak": streak,
        "explanation": expl,
        "explanation_sources": srcs,
        "why": why_msg,
    }


def reexplain(state: AgentState) -> AgentState:
    """Re-explain the same topic from notes and ask again."""
    concept = state["current_concept"]
    score = _get_score(state["student_id"], concept, db_path=state.get("db_path"))
    expl, srcs = _explain_from_notes(
        concept,
        session_id=state.get("session_id", ""),
        use_mock=state.get("use_mock"),
        db_path=state.get("db_path"),
    )
    return {
        "difficulty": scoring.get_difficulty(score),
        "last_prereq": "",
        "prereq_streak": 0,
        "explanation": expl,
        "explanation_sources": srcs,
        "why": f"Prerequisites are strong, so let's review {concept} from your notes and try again.",
    }


def advance(state: AgentState) -> AgentState:
    """Raise difficulty or move to the next target topic."""
    db_path = state.get("db_path")
    student_id = state["student_id"]
    concept = state["current_concept"]
    targets = state.get("target_concepts") or [concept]
    score = _get_score(student_id, concept, db_path=db_path)

    if _all_targets_mastered(student_id, targets, db_path=db_path):
        return {
            "status": "completed",
            "last_prereq": "",
            "prereq_streak": 0,
            "explanation": "",
            "why": f"Goal reached! Mastered '{concept}' (score {score:.2f}) and all target concepts.",
        }

    queue = list(state.get("prereq_queue") or [])
    if queue:
        next_c = queue.pop(0)
        return {
            "current_concept": next_c,
            "prereq_queue": queue,
            "difficulty": scoring.get_difficulty(_get_score(student_id, next_c, db_path=db_path)),
            "last_prereq": "",
            "prereq_streak": 0,
            "explanation": "",
            "why": f"Strong score on '{concept}' ({score:.2f})! Returning to '{next_c}'.",
        }

    remaining = [t for t in targets if _get_score(student_id, t, db_path=db_path) <= config.HARD_ABOVE]
    next_c = remaining[0] if remaining else concept
    return {
        "current_concept": next_c,
        "difficulty": scoring.get_difficulty(_get_score(student_id, next_c, db_path=db_path)),
        "last_prereq": "",
        "prereq_streak": 0,
        "explanation": "",
        "why": f"Strong score on '{concept}' ({score:.2f})! Advancing to '{next_c}'.",
    }


def _same_topic_node(state: AgentState) -> AgentState:
    concept = state["current_concept"]
    score = _get_score(state["student_id"], concept, db_path=state.get("db_path"))
    return {
        "difficulty": scoring.get_difficulty(score),
        "last_prereq": "",
        "prereq_streak": 0,
        "explanation": "",
        "why": f"Good answer on '{concept}' (score {score:.2f}). Continuing with another {scoring.get_difficulty(score)} question.",
    }


def _stop_max_node(state: AgentState) -> AgentState:
    return {
        "status": "stopped_max_steps",
        "why": f"Stopped after reaching MAX_AGENT_STEPS ({config.MAX_AGENT_STEPS}).",
    }


# --- LangGraph Builders ---

def build_start_graph():
    if not HAS_LANGGRAPH:
        return None
    g = StateGraph(AgentState)
    g.add_node("pick_topic", pick_topic)
    g.add_node("make_question", make_question)
    g.add_node("wait_for_answer", wait_for_answer)
    g.set_entry_point("pick_topic")
    g.add_edge("pick_topic", "make_question")
    g.add_edge("make_question", "wait_for_answer")
    g.add_edge("wait_for_answer", END)
    return g.compile()


def build_submit_graph():
    if not HAS_LANGGRAPH:
        return None
    g = StateGraph(AgentState)
    g.add_node("grade_node", grade_node)
    g.add_node("update_node", update_node)
    g.add_node("explain_prereq", explain_prereq)
    g.add_node("reexplain", reexplain)
    g.add_node("advance", advance)
    g.add_node("same_topic", _same_topic_node)
    g.add_node("stop_max", _stop_max_node)
    g.add_node("make_question", make_question)
    g.add_node("wait_for_answer", wait_for_answer)

    g.set_entry_point("grade_node")
    g.add_edge("grade_node", "update_node")
    g.add_conditional_edges(
        "update_node",
        check_prereqs,
        {
            "explain_prereq": "explain_prereq",
            "reexplain": "reexplain",
            "advance": "advance",
            "same_topic": "same_topic",
            "stop_max": "stop_max",
            END: END,
        },
    )
    g.add_edge("explain_prereq", "make_question")
    g.add_edge("reexplain", "make_question")
    g.add_edge("same_topic", "make_question")
    g.add_conditional_edges(
        "advance",
        lambda s: END if s.get("status") == "completed" else "make_question",
        {"make_question": "make_question", END: END},
    )
    g.add_edge("stop_max", END)
    g.add_edge("make_question", "wait_for_answer")
    g.add_edge("wait_for_answer", END)
    return g.compile()


def start_session(
    student_id: str,
    concept: str,
    *,
    target_concepts: Optional[list[str]] = None,
    use_mock: Optional[bool] = None,
    db_path: Optional[str] = None,
) -> AgentState:
    """Start an adaptive session, save state to SQLite, and return first question."""
    db.init_db(db_path)
    db.add_student(student_id, db_path=db_path)
    c_norm = (concept or "").strip().lower()
    targets = [t.strip().lower() for t in (target_concepts or [c_norm]) if t.strip()]

    initial: AgentState = {
        "session_id": f"sess_{uuid.uuid4().hex[:8]}",
        "student_id": student_id,
        "target_concepts": targets,
        "current_concept": c_norm,
        "difficulty": scoring.get_difficulty(_get_score(student_id, c_norm, db_path=db_path)),
        "step_count": 0,
        "prereq_queue": [],
        "why": f"Starting adaptive session on '{c_norm}'.",
        "status": "need_answer",
        "history": [],
        "empty_count": 0,
        "last_prereq": "",
        "prereq_streak": 0,
        "use_mock": use_mock,
        "db_path": db_path,
    }

    graph = build_start_graph()
    if graph is not None:
        state = graph.invoke(initial)
    else:
        state = {**initial, **pick_topic(initial)}
        state = {**state, **make_question(state)}
        if state.get("status") not in {"completed", "stopped_max_steps", "error"}:
            state = {**state, **wait_for_answer(state)}

    db.save_agent_state(state["session_id"], student_id, dict(state), db_path=db_path)
    return state


def submit_answer(state: AgentState, student_answer: str) -> AgentState:
    """Submit an answer, run decision rules, persist state to SQLite, and return next state."""
    db_path = state.get("db_path")
    inp: AgentState = {**state, "student_answer": student_answer}

    graph = build_submit_graph()
    if graph is not None:
        out = graph.invoke(inp)
    else:
        s1 = {**inp, **grade_node(inp)}
        s2 = {**s1, **update_node(s1)}
        route = check_prereqs(s2)
        if route == END:
            out = s2
        elif route == "stop_max":
            out = {**s2, **_stop_max_node(s2)}
        else:
            branch_fn = {
                "explain_prereq": explain_prereq,
                "reexplain": reexplain,
                "advance": advance,
                "same_topic": _same_topic_node,
            }[route]
            s3 = {**s2, **branch_fn(s2)}
            if s3.get("status") == "completed":
                out = s3
            else:
                s4 = {**s3, **make_question(s3)}
                out = {**s4, **wait_for_answer(s4)} if s4.get("status") != "error" else s4

    db.save_agent_state(out["session_id"], out["student_id"], dict(out), db_path=db_path)
    return out
