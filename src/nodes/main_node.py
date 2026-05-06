import json
from groq import Groq

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import GROQ_API_KEY, MAIN_MODEL
from src.prompts.main_node_prompt import MAIN_NODE_SYSTEM_PROMPT
from src.tools.rag import retrieve
from src.tools.state_io import update_case, create_case
from src.nodes.analyser import analyser_node

client = Groq(api_key=GROQ_API_KEY)

def main_node(state: dict) -> dict:
    user_message = state.get("user_message", "")
    parsed_text = state.get("parsed_text", "")
    case_state = state.get("case_state", {})
    case_id = state.get("case_id")
    working_facts = state.get("working_facts", {})
    
    # 1. Retrieve from RAG
    query = user_message
    if case_state:
        query = f"procedure statutory requirements {case_state.get('case_type', '')} {case_state.get('procedural_stage', '')} " + query
    elif "138" in user_message or "cheque" in user_message.lower():
        query = "Section 138 NI Act notice reply procedure " + query
        
    if parsed_text:
        query += " " + parsed_text[:500]
    retrievals = retrieve(query, k=5)
    
    state["retrievals"] = retrievals
    
    # 2. Call Analyser
    analyser_result = analyser_node(state)
    analyser_output = analyser_result.get("analyser_output")
    
    if analyser_output and hasattr(analyser_output, 'extracted_facts') and analyser_output.extracted_facts:
        working_facts.update(analyser_output.extracted_facts)
    
    needs_draft = False
    draft_template = None
    needs_hearing_prep = False
    ui_chips = []
    
    if analyser_output:
        for action in analyser_output.recommended_actions:
            if action.action_type == "generate_draft":
                needs_draft = True
                draft_template = action.details.get("template_name")
                if action.needs_confirmation:
                    ui_chips.append({"label": f"Confirm Draft: {draft_template}", "action": "confirm_draft", "template": draft_template})
            elif action.action_type == "trigger_handoff":
                needs_draft = True
                draft_template = "nalsa_form_a"
            elif action.action_type == "create_case":
                if not case_id:
                    case_data = action.details
                    case_data["key_facts"] = working_facts
                    status = case_data.get("status", "active")
                    case_id = create_case(case_data, status=status)
                    state["case_id"] = case_id
                    ui_chips.append({"label": f"Created {status} case", "action": "none"})
            
            # Auto-update state for non-confirmation actions
            if case_id and not action.needs_confirmation:
                if action.action_type == "update_posture":
                    update_case(case_id, action.details)
    
    # 3. Compose final reply
    context = {
        "user_message": user_message,
        "chat_history": state.get("chat_history", []),
        "working_facts": working_facts,
        "analyser_output": analyser_output.model_dump() if analyser_output else {}
    }
    
    messages = [
        {"role": "system", "content": MAIN_NODE_SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(context, default=str)}
    ]
    
    try:
        response = client.chat.completions.create(
            model=MAIN_MODEL,
            messages=messages
        )
        final_reply = response.choices[0].message.content
    except Exception as e:
        print(f"Main Node Error: {e}")
        final_reply = "I encountered an error processing your request."
        
    citations = analyser_output.citations if analyser_output else []
    
    return {
        "analyser_output": analyser_output,
        "retrievals": retrievals,
        "needs_draft": needs_draft,
        "draft_template": draft_template,
        "needs_hearing_prep": needs_hearing_prep,
        "final_reply": final_reply,
        "citations": [c.model_dump() for c in citations],
        "ui_chips": ui_chips,
        "working_facts": working_facts,
        "case_id": case_id
    }
