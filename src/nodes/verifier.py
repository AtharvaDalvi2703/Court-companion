import json
import time
from anthropic import Anthropic

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import ANTHROPIC_API_KEY, VERIFIER_MODEL
from src.prompts.verifier_prompt import VERIFIER_SYSTEM_PROMPT
from src.models.verifier_output import VerifierOutput
from src.tools.template_filler import load_checklist
from src.tools.logger import log_node_call, call_with_retry

client = Anthropic(api_key=ANTHROPIC_API_KEY)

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
        {"role": "user", "content": json.dumps(context)}
    ]
    
    system_prompt = VERIFIER_SYSTEM_PROMPT + "\n\nReturn ONLY the raw JSON object. Do NOT include markdown formatting like ```json."
    
    t0 = time.time()
    try:
        def _call():
            return client.messages.create(
                model=VERIFIER_MODEL,
                max_tokens=4096,
                system=system_prompt,
                messages=messages
            )
        response = call_with_retry(_call)
        output_str = response.content[0].text
        try:
            output_dict = json.loads(output_str)
        except json.JSONDecodeError:
            output_str = output_str.strip()
            if output_str.startswith("```json"):
                output_str = output_str[7:]
            elif output_str.startswith("```"):
                output_str = output_str[3:]
            if output_str.endswith("```"):
                output_str = output_str[:-3]
            output_dict = json.loads(output_str.strip())
        verifier_output = VerifierOutput(**output_dict)
        log_node_call("Verifier", f"template={template_used}", f"passed={verifier_output.passed}", (time.time()-t0)*1000)
        return {"verifier_output": verifier_output}
    except Exception as e:
        log_node_call("Verifier", f"template={template_used}", f"ERROR={e}", (time.time()-t0)*1000)
        print(f"Verifier Error: {e}")
        return {"verifier_output": None}
