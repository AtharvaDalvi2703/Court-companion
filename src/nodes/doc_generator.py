import json
import time
from anthropic import Anthropic

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import ANTHROPIC_API_KEY, GENERATOR_MODEL
from src.prompts.doc_generator_prompt import DOC_GENERATOR_SYSTEM_PROMPT
from src.models.generator_output import GeneratorOutput
from src.tools.rag import retrieve
from src.tools.logger import log_node_call, call_with_retry

client = Anthropic(api_key=ANTHROPIC_API_KEY)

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
        {"role": "user", "content": json.dumps(context, default=str)}
    ]
    
    system_prompt = DOC_GENERATOR_SYSTEM_PROMPT + "\n\nReturn ONLY the raw JSON object. Do NOT include markdown formatting like ```json."
    
    t0 = time.time()
    try:
        def _call():
            return client.messages.create(
                model=GENERATOR_MODEL,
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
        
        # Render the template using the extracted facts
        from src.tools.template_filler import render_template
        rendered = render_template(template_name, output_dict.get("key_facts_used", {}))
        output_dict["rendered_draft"] = rendered
        
        generator_output = GeneratorOutput(**output_dict)
        log_node_call("DocGenerator", f"template={template_name}", f"draft_len={len(rendered)}", (time.time()-t0)*1000)
        return {"generated_draft": generator_output}
    except Exception as e:
        log_node_call("DocGenerator", f"template={template_name}", f"ERROR={e}", (time.time()-t0)*1000)
        print(f"Generator Error: {e}")
        return {"generated_draft": None}
