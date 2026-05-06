import json
from groq import Groq

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import GROQ_API_KEY, VERIFIER_MODEL
from src.prompts.verifier_prompt import VERIFIER_SYSTEM_PROMPT
from src.models.verifier_output import VerifierOutput
from src.tools.template_filler import load_checklist

client = Groq(api_key=GROQ_API_KEY)

def verifier_node(state: dict) -> dict:
    generated_draft = state.get("generated_draft")
    if not generated_draft:
        return {"verifier_output": None}
        
    template_used = generated_draft.template_used
    checklist = load_checklist(template_used)
    
    context = {
        "rendered_draft": generated_draft.rendered_draft,
        "checklist": checklist
    }
    
    messages = [
        {"role": "system", "content": VERIFIER_SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(context)}
    ]
    
    try:
        response = client.chat.completions.create(
            model=VERIFIER_MODEL,
            messages=messages,
            response_format={"type": "json_object"}
        )
        output_str = response.choices[0].message.content
        output_dict = json.loads(output_str)
        verifier_output = VerifierOutput(**output_dict)
        return {"verifier_output": verifier_output}
    except Exception as e:
        print(f"Verifier Error: {e}")
        return {"verifier_output": None}
