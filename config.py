import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")

if not ANTHROPIC_API_KEY:
    raise ValueError("Missing ANTHROPIC_API_KEY in .env file. Please ensure it is set.")

# Model identifiers
MAIN_MODEL = os.environ.get("MAIN_MODEL", "claude-sonnet-4-5-20250929")
ANALYSER_MODEL = os.environ.get("ANALYSER_MODEL", "claude-sonnet-4-5-20250929")
GENERATOR_MODEL = os.environ.get("GENERATOR_MODEL", "claude-sonnet-4-5-20250929")
VERIFIER_MODEL = os.environ.get("VERIFIER_MODEL", "claude-sonnet-4-5-20250929")
HEARING_PREP_MODEL = os.environ.get("HEARING_PREP_MODEL", "claude-haiku-4-5-20251001")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-m3")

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
