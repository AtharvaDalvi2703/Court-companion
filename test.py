import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))
from src.graph.build_graph import graph

state = {
    "user_message": "I received a cheque bounce notice today. The cheque was for ₹50,000 from Sharma. It bounced because of insufficient funds. The notice gives me 15 days. The cheque number is 456712 and it was from HDFC Bank, dated 15 October 2025.",
    "uploaded_file_path": None,
    "parsed_text": None,
    "case_id": None,
    "case_state": {},
    "working_facts": {},
    "retrievals": [],
    "needs_draft": False,
    "needs_hearing_prep": False,
    "ui_chips": [],
    "citations": [],
    "final_reply": ""
}
try:
    res = graph.invoke(state)
    print("SUCCESS")
    print(res.keys())
except Exception as e:
    import traceback
    traceback.print_exc()
