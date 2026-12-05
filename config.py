# config.py : all project settings live here
import os

# Embedding model (turns text into numbers). MiniLM gives 384 numbers per chunk.
EMBED_MODEL = "all-MiniLM-L6-v2"

# How we cut documents into pieces
CHUNK_WORDS = 400       # words in each chunk
CHUNK_OVERLAP = 60      # words shared between neighbouring chunks

# How many chunks to fetch when searching
TOP_K = 4

# Where the vector database is saved on disk
CHROMA_PATH = "data/chroma"

# The 384 in the name is on purpose: this library only accepts 384-number vectors.
# If you ever change EMBED_MODEL, change this name too and re-add all documents.
COLLECTION = "notes_384"
# If the best chunk is farther than this, the notes probably do not cover the question
MAX_DISTANCE = 1.5

# Models to try in order. If one is busy or missing, the next one is used.
GEMINI_MODELS = ["gemini-3.5-flash", "gemini-3.7-flash", "gemini-3.8-flash"]

# Learning Side settings (Arathi)
USE_MOCK = os.getenv("USE_MOCK", "true").lower() in ("1", "true", "yes")
SQLITE_PATH = os.getenv("SQLITE_PATH", os.getenv("SQLITE_DB_PATH", "data/learning.db"))
SQLITE_DB_PATH = SQLITE_PATH  # alias

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")  # "gemini" or "openai"
GENERATION_MODEL = os.getenv("GENERATION_MODEL", "gemini-3.5-flash-lite")
GRADER_MODEL = os.getenv("GRADER_MODEL", os.getenv("GRADING_MODEL", "gemini-3.5-flash-lite"))
GRADING_MODEL = GRADER_MODEL  # alias
GRADER_TEMPERATURE = 0

START_SCORE = 0.5
MAX_AGENT_STEPS = 8
EASY_BELOW = 0.4
HARD_ABOVE = 0.7
MASTERY_WEAK_THRESHOLD = EASY_BELOW
MASTERY_STRONG_THRESHOLD = HARD_ABOVE
