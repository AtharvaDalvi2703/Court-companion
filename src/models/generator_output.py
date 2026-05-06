from pydantic import BaseModel
from src.models.analyser_output import Citation

class GeneratorOutput(BaseModel):
    rendered_draft: str
    template_used: str
    key_facts_used: dict
    citations: list[Citation]
