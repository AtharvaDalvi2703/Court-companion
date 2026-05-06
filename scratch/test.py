import sys
import json
import logging
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from src.graph.build_graph import graph

logging.getLogger("httpx").setLevel(logging.WARNING)

def run_turn(user_msg, state):
    state["user_message"] = user_msg
    print(f"\n==== USER: {user_msg} ====")
    result = graph.invoke(state)
    print("\n[AI REPLY]:", result.get("final_reply"))
    if result.get("generated_draft"):
        draft = result["generated_draft"]
        print("\n[DRAFT]:", draft.rendered_draft[:500] + "...")
        print("[FACTS USED]:", draft.key_facts_used)
    
    if result.get("verifier_output"):
        vo = result["verifier_output"]
        print(f"\n[VERIFIER]: Passed={vo.passed}, Missing={vo.missing_items}")
    
    print("\n[UI CHIPS]:", result.get("ui_chips"))
    if result.get("citations"):
        print("[CITATIONS]:", result.get("citations"))
        
    return result

if __name__ == "__main__":
    initial_state = {
        "user_message": "",
        "chat_history": [],
        "working_facts": {},
        "retrievals": [],
        "case_state": {},
        "ui_chips": []
    }
    
    t1_msg = "Hi I got a paper today from a lawyer about a cheque I gave to Rajesh Sharma for ₹50,000. The bank said insufficient funds. The paper says I have 15 days to pay. Cheque number 456712, HDFC Bank, dated 15 October 2025."
    state = run_turn(t1_msg, initial_state)
    
    # Save the history
    state["chat_history"].append({"role": "user", "content": t1_msg})
    state["chat_history"].append({"role": "assistant", "content": state.get("final_reply", "")})
    
    # We need to simulate the UI loading the case state for the next turn
    if state.get("case_id"):
        from src.tools.state_io import get_case
        case_db = get_case(state["case_id"])
        state["case_state"] = case_db
        print(f"\n[CASE UPDATED]: Title: {case_db.get('case_title')}, Facts: {case_db.get('key_facts')}")
    
    t2_msg = "Generate a reply notice. I dispute the amount, only ₹30,000 was actually owed."
    state = run_turn(t2_msg, state)

