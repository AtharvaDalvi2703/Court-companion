import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")

if not GROQ_API_KEY or not GOOGLE_API_KEY:
    raise ValueError("Missing GROQ_API_KEY or GOOGLE_API_KEY in .env file. Please ensure they are set.")

# Model identifiers
MAIN_MODEL = os.environ.get("MAIN_MODEL", "llama-3.3-70b-versatile")
ANALYSER_MODEL = os.environ.get("ANALYSER_MODEL", "llama-3.3-70b-versatile")
GENERATOR_MODEL = os.environ.get("GENERATOR_MODEL", "llama-3.3-70b-versatile")
VERIFIER_MODEL = os.environ.get("VERIFIER_MODEL", "openai/gpt-oss-120b")
HEARING_PREP_MODEL = os.environ.get("HEARING_PREP_MODEL", "llama-3.1-8b-instant")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "models/text-embedding-004")

# Paths (Compute relative to project root)
PROJECT_ROOT = Path(__file__).parent.resolve()
CHROMA_DIR = PROJECT_ROOT / "corpus" / "chroma_db"
DB_DIR = PROJECT_ROOT / "db"
SQLITE_PATH = DB_DIR / "courtcompanion.db"
DATA_DIR = PROJECT_ROOT / "data"
TEMPLATE_DIR = DATA_DIR / "templates"
CHECKLIST_DIR = DATA_DIR / "checklists"

# Ensure directories exist
CHROMA_DIR.mkdir(parents=True, exist_ok=True)
DB_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
CHECKLIST_DIR.mkdir(parents=True, exist_ok=True)
