import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))
from src.graph.build_graph import graph

state = {
    "user_message": "Yes go ahead, draft a reply notice for my cheque bounce case. The cheque is 456712 for 50000 INR. Rajesh Sharma.",
    "uploaded_file_path": None,
    "parsed_text": None,
    "case_id": "test_case",
    "case_state": {},
    "working_facts": {},
    "chat_history": [],
    "retrievals": [],
    "needs_draft": False,
    "needs_hearing_prep": False,
    "ui_chips": [],
    "citations": [],
    "final_reply": ""
}
res = graph.invoke(state)
print("--- FINAL REPLY ---")
print(res.get("final_reply"))
print("--- NEEDS DRAFT ---")
print(res.get("needs_draft"))
print("--- GENERATED DRAFT ---")
if res.get("generated_draft"):
    print(res["generated_draft"].rendered_draft)
else:
    print("NO DRAFT GENERATED")
