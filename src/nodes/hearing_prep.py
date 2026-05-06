import os
import time
from anthropic import Anthropic

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import ANTHROPIC_API_KEY, HEARING_PREP_MODEL
from src.prompts.hearing_prep_prompt import HEARING_PREP_SYSTEM_PROMPT
from src.tools.logger import log_node_call, call_with_retry

client = Anthropic(api_key=ANTHROPIC_API_KEY)

def hearing_prep_node(state: dict) -> dict:
    case_state = state.get("case_state", {})
    if not case_state:
        return {"hearing_brief": None}
        
    messages = [
        {"role": "user", "content": f"Case state: {case_state}"}
    ]
    
    t0 = time.time()
    try:
        def _call():
            return client.messages.create(
                model=HEARING_PREP_MODEL,
                max_tokens=4096,
                system=HEARING_PREP_SYSTEM_PROMPT,
                messages=messages
            )
        response = call_with_retry(_call)
        brief = response.content[0].text
        log_node_call("HearingPrep", "case_state", f"brief_len={len(brief)}", (time.time()-t0)*1000)
        return {"hearing_brief": brief}
    except Exception as e:
        log_node_call("HearingPrep", "case_state", f"ERROR={e}", (time.time()-t0)*1000)
        print(f"Hearing Prep Error: {e}")
        return {"hearing_brief": None}
