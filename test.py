import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))
import os
os.environ["ANALYSER_MODEL"] = "llama-3.1-8b-instant"
os.environ["MAIN_MODEL"] = "llama-3.1-8b-instant"
from src.graph.build_graph import graph

state = {
    "user_message": "Hi, I had filed an application 2 months back asking the municipal corporation to give me information about the construction permit for the building next to my house. I'm worried it's illegal construction. They never replied. I sent the application by registered post on 15 August 2025 and paid the ₹10 fee. Now I don't know what to do. Can I do something or is it too late?",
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
