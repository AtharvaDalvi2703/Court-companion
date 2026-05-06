import json
from groq import Groq

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import GROQ_API_KEY, ANALYSER_MODEL
from src.prompts.analyser_prompt import ANALYSER_SYSTEM_PROMPT
from src.models.analyser_output import AnalyserOutput

client = Groq(api_key=GROQ_API_KEY)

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
        {"role": "system", "content": ANALYSER_SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(context, default=str)}
    ]
    
    try:
        response = client.chat.completions.create(
            model=ANALYSER_MODEL,
            messages=messages,
            response_format={"type": "json_object"}
        )
        output_str = response.choices[0].message.content
        output_dict = json.loads(output_str)
        analyser_output = AnalyserOutput(**output_dict)
        return {"analyser_output": analyser_output}
    except Exception as e:
        print(f"Analyser Error: {e}")
        return {"analyser_output": None}
