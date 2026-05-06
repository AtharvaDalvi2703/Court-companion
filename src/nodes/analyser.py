import json
import time
from anthropic import Anthropic

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import ANTHROPIC_API_KEY, ANALYSER_MODEL
from src.prompts.analyser_prompt import ANALYSER_SYSTEM_PROMPT
from src.models.analyser_output import AnalyserOutput
from src.tools.logger import log_node_call, call_with_retry

client = Anthropic(api_key=ANTHROPIC_API_KEY)

def analyser_node(state: dict) -> dict:
    user_message = state.get("user_message", "")
    case_state = state.get("case_state", {})
    parsed_text = state.get("parsed_text", "")
    retrievals = state.get("retrievals", [])

    context = {
        "user_message": user_message,
        "case_state": case_state,
        "parsed_text": parsed_text,
        "retrievals": retrievals
    }
    
    messages = [
        {"role": "user", "content": json.dumps(context, default=str)}
    ]
    
    system_prompt = ANALYSER_SYSTEM_PROMPT + "\n\nReturn ONLY the raw JSON object. Do NOT include markdown formatting like ```json."
    
    t0 = time.time()
    try:
        def _call():
            return client.messages.create(
                model=ANALYSER_MODEL,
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
            
        analyser_output = AnalyserOutput(**output_dict)
        log_node_call("Analyser", f"msg={user_message[:100]}", f"actions={len(analyser_output.recommended_actions)}", (time.time()-t0)*1000)
        return {"analyser_output": analyser_output}
    except Exception as e:
        log_node_call("Analyser", f"msg={user_message[:100]}", f"ERROR={e}", (time.time()-t0)*1000)
        print(f"Analyser Error: {e}")
        return {"analyser_output": None}
