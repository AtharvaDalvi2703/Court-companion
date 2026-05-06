import json
from groq import Groq

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import GROQ_API_KEY, GENERATOR_MODEL
from src.prompts.doc_generator_prompt import DOC_GENERATOR_SYSTEM_PROMPT
from src.models.generator_output import GeneratorOutput
from src.tools.rag import retrieve

client = Groq(api_key=GROQ_API_KEY)

def doc_generator_node(state: dict) -> dict:
    template_name = state.get("draft_template")
    case_state = state.get("case_state", {})
    user_message = state.get("user_message", "")
    
    if not template_name:
        return {"generated_draft": None}
        
    retrievals = retrieve(f"statutory requirements for {template_name}", k=3)
    raw_template_path = Path("data/templates") / f"{template_name}.j2"
    raw_template = raw_template_path.read_text(encoding="utf-8") if raw_template_path.exists() else ""
    
    context = {
        "template_name": template_name,
        "raw_template": raw_template,
        "key_facts": case_state.get("key_facts", {}),
        "working_facts": state.get("working_facts", {}),
        "user_message": user_message,
        "retrievals": retrievals
    }
    
    messages = [
        {"role": "system", "content": DOC_GENERATOR_SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(context, default=str)}
    ]
    
    try:
        response = client.chat.completions.create(
            model=GENERATOR_MODEL,
            messages=messages,
            response_format={"type": "json_object"}
        )
        output_str = response.choices[0].message.content
        output_dict = json.loads(output_str)
        generator_output = GeneratorOutput(**output_dict)
        return {"generated_draft": generator_output}
    except Exception as e:
        print(f"Generator Error: {e}")
        return {"generated_draft": None}
