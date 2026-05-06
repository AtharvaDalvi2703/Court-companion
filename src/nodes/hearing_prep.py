import os
from groq import Groq

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import GROQ_API_KEY, HEARING_PREP_MODEL
from src.prompts.hearing_prep_prompt import HEARING_PREP_SYSTEM_PROMPT

client = Groq(api_key=GROQ_API_KEY)

def hearing_prep_node(state: dict) -> dict:
    case_state = state.get("case_state", {})
    if not case_state:
        return {"hearing_brief": None}
        
    messages = [
        {"role": "system", "content": HEARING_PREP_SYSTEM_PROMPT},
        {"role": "user", "content": f"Case state: {case_state}"}
    ]
    
    try:
        response = client.chat.completions.create(
            model=HEARING_PREP_MODEL,
            messages=messages
        )
        brief = response.choices[0].message.content
        return {"hearing_brief": brief}
    except Exception as e:
        print(f"Hearing Prep Error: {e}")
        return {"hearing_brief": None}
