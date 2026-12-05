# adaptive-learning-assistant

## Learning Side (Arathi)

### How to Run
1. Activate your virtual environment and install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your `GEMINI_API_KEY` (or `OPENAI_API_KEY`).
3. Launch the Streamlit app:
   ```powershell
   streamlit run app/main.py
   ```
4. Run unit tests:
   ```powershell
   python -m pytest tests/
   ```

### Architecture
- `config.py`: Shared configuration (`GRADER_MODEL`, `GRADER_TEMPERATURE`, `START_SCORE`, `MAX_AGENT_STEPS`, `EASY_BELOW`, `HARD_ABOVE`, `SQLITE_PATH`, `USE_MOCK`).
- `adaptive/llm.py`: Shared `call_llm()` wrapper with timing, token logging to SQLite `calls`, retry-once, and prompt caching.
- `adaptive/db.py`: SQLite layer (`students`, `concepts`, `attempts`, `mastery`, `calls`, `agent_states`) with parameterised queries and input validation.
- `adaptive/stub.py` & `data/fake_chunks.json`: 10 mock ML chunks for independent testing.
- `adaptive/retrieval_adapter.py`: Connects to Lavanya's `knowledge/` functions (`retrieve`, `get_prereqs`, `ingest`) when `USE_MOCK = False`, or falls back to `stub.py`.
- `adaptive/quiz.py`: Grounded quiz generator (`short` and `mcq`) enforcing valid `source_chunk_id`.
- `adaptive/grader.py`: Consistent answer grader (`GRADER_TEMPERATURE = 0`), plain-code MCQ grading, and empty-answer handling.
- `adaptive/scoring.py`: Mastery score updates, difficulty mapping, and weak/strong concept queries.
- `adaptive/agent.py`: LangGraph `StateGraph` adaptive tutor (`pick_topic`, `make_question`, `wait_for_answer`, `grade_node`, `update_node`, `check_prereqs`, `explain_prereq`, `reexplain`, `advance`) with SQLite state persistence.
- `adaptive/metrics.py`: Computes tokens per call, average response time, call counts, and average cost per session from `calls`.
- `app/quiz_page.py`, `app/dashboard.py`, `app/main.py`: Streamlit Quiz, Adaptive Tutor, OCR Review Box, and Progress Dashboard.

### Mastery Formula & Difficulty Rules
- Update rule: `new_score = 0.7 * old_score + 0.3 * (1 if correct else 0)` (new concepts start at `0.5`).
- Difficulty mapping: `< 0.4` → `easy`, `0.4` to `0.7` → `medium`, `> 0.7` → `hard`.

### Agent Stop Rules
- `step_count` reaches `MAX_AGENT_STEPS` (`8`).
- Goal reached: all target concepts are above `0.7`.
- An error occurs (state is saved and a friendly message is shown).
- Human needed: student enters `quit`/`exit`/`stop` or submits an empty answer twice in a row.
- Same prerequisite is never asked more than 2 times in a row.
