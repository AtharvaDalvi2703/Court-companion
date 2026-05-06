from jinja2 import Environment, FileSystemLoader
import yaml

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import TEMPLATE_DIR, CHECKLIST_DIR

env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)))

def render_template(template_name: str, context: dict) -> str:
    """Load template_name (e.g., 's138_notice') from data/templates/, render with context, return string."""
    template = env.get_template(f"{template_name}.j2")
    return template.render(**context)

def load_checklist(template_name: str) -> dict:
    """Load corresponding YAML checklist from data/checklists/."""
    yaml_path = CHECKLIST_DIR / f"{template_name}.yaml"
    if not yaml_path.exists():
        return {}
    with open(yaml_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
