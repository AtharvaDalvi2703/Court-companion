import streamlit as st
import tempfile
import os
import pandas as pd

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from src.tools.state_io import init_db, list_upcoming, list_cases, get_case, create_case
from src.tools.parser import parse_pdf
from src.graph.build_graph import graph

def init_session_state():
    if "messages" not in st.session_state:
        st.session_state.messages = {}
    if "db_initialized" not in st.session_state:
        init_db()
        st.session_state.db_initialized = True
    if "working_facts" not in st.session_state:
        st.session_state.working_facts = {}

def run_graph(user_msg: str, pdf_path: str = None, case_id: str = None, chat_history: list = None):
    parsed_text = None
    if pdf_path:
        try:
            parsed_text = parse_pdf(pdf_path)
        except Exception as e:
            parsed_text = f"[PDF Parsing Error: {e}]"
            
    case_state = get_case(case_id) if case_id else {}
    
    state = {
        "user_message": user_msg,
        "chat_history": chat_history or [],
        "uploaded_file_path": pdf_path,
        "parsed_text": parsed_text,
        "case_id": case_id,
        "case_state": case_state,
        "working_facts": st.session_state.working_facts,
        "retrievals": [],
        "needs_draft": False,
        "needs_hearing_prep": False,
        "ui_chips": [],
        "citations": [],
        "final_reply": ""
    }
    
    result = graph.invoke(state)
    return result

def render_chat(case_id: str = None):
    chat_key = case_id if case_id else "general"
    if chat_key not in st.session_state.messages:
        st.session_state.messages[chat_key] = []
        
    for msg in st.session_state.messages[chat_key]:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            if "citations" in msg:
                for cit in msg["citations"]:
                    with st.expander(f"Citation: {cit['source']} {cit.get('section', '')}"):
                        st.write(cit.get("quoted_text", ""))
            if "draft" in msg:
                st.code(msg["draft"])
            
    user_input = st.chat_input("Type your message...")
    uploaded_file = st.sidebar.file_uploader("Upload PDF Context", type=["pdf"])
    
    if user_input:
        st.session_state.messages[chat_key].append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.write(user_input)
            
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                pdf_path = None
                if uploaded_file:
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                        tmp.write(uploaded_file.getvalue())
                        pdf_path = tmp.name
                        
                chat_history = st.session_state.messages[chat_key][-6:] if len(st.session_state.messages[chat_key]) > 0 else []
                result = run_graph(user_input, pdf_path, case_id, chat_history)
                
                if "working_facts" in result:
                    st.session_state.working_facts = result["working_facts"]
                    
                new_case_id = result.get("case_id")
                
                reply = result.get("final_reply", "I couldn't process that.")
                st.write(reply)
                
                msg_data = {"role": "assistant", "content": reply}
                
                if result.get("citations"):
                    msg_data["citations"] = result["citations"]
                    for cit in result["citations"]:
                        with st.expander(f"Citation: {cit['source']} {cit.get('section', '')}"):
                            st.write(cit.get("quoted_text", ""))
                            
                if result.get("generated_draft") and hasattr(result["generated_draft"], "rendered_draft"):
                    draft_text = result["generated_draft"].rendered_draft
                    st.code(draft_text)
                    msg_data["draft"] = draft_text
                    
                if result.get("ui_chips"):
                    for chip in result["ui_chips"]:
                        if st.button(chip["label"]):
                            st.write(f"Action triggered: {chip['action']}")
                            
                st.session_state.messages[chat_key].append(msg_data)
                
                if new_case_id and new_case_id != case_id:
                    st.session_state.current_case = new_case_id
                    
                    # Migrate messages to the new case id
                    if chat_key == "general":
                        st.session_state.messages[new_case_id] = st.session_state.messages["general"]
                        st.session_state.messages["general"] = []
                    
                    st.rerun()

def main():
    st.set_page_config(page_title="Court Companion", layout="wide")
    init_session_state()
    
    st.title("Court Companion")
    
    # Top Panel
    st.subheader("Urgent in next 48 hours")
    upcoming = list_upcoming(48)
    if not upcoming:
        st.write("No urgent hearings or deadlines.")
    else:
        for item in upcoming:
            st.info(f"{item['title']} - {item['kind'].capitalize()} on {item['date']}: {item['description']}")
            
    # Sidebar Navigation
    st.sidebar.title("Navigation")
    view = st.sidebar.radio("Go to", ["Chat", "Active Cases", "Pre-Case", "Calendar", "Alerts", "General Info"])
    
    if view == "Chat":
        if "current_case" in st.session_state and st.session_state.current_case:
            st.subheader(f"Case Chat: {st.session_state.current_case}")
            render_chat(st.session_state.current_case)
        else:
            st.subheader("General Chat")
            render_chat(None)
            
    elif view == "Active Cases":
        st.header("Active Cases")
        cases = list_cases("active")
        if not cases:
            st.write("No active cases.")
        else:
            for c in cases:
                with st.expander(f"{c['case_title']} ({c['case_type']})"):
                    st.write(f"Stage: {c['procedural_stage']}")
                    st.write(f"Next Hearing: {c['next_hearing_date']}")
                    if st.button("Open Chat", key=f"chat_{c['case_id']}"):
                        st.session_state.current_case = c['case_id']
                        st.rerun()
                        
    elif view == "Pre-Case":
        st.header("Pre-Cases")
        cases = list_cases("pre_case")
        if not cases:
            st.write("No pre-cases.")
        else:
            for c in cases:
                with st.expander(f"{c['case_title']}"):
                    if st.button("Open Chat", key=f"chat_{c['case_id']}"):
                        st.session_state.current_case = c['case_id']
                        st.rerun()
                        
    elif view == "Calendar":
        st.header("Calendar")
        upcoming_all = list_upcoming(9999)
        if upcoming_all:
            df = pd.DataFrame(upcoming_all)
            st.dataframe(df)
        else:
            st.write("Calendar is empty.")
            
    elif view == "Alerts":
        st.header("Alerts")
        cases = list_cases("active") + list_cases("pre_case")
        alerts = [c for c in cases if c.get('handoff_recommended')]
        if not alerts:
            st.write("No alerts.")
        for a in alerts:
            st.warning(f"{a['case_title']}: {a['handoff_reason']}")
            st.write(f"Contact DLSA: {a.get('dlsa_contact', 'Mumbai DLSA - 022-XXXXXXX')}")
            
    elif view == "General Info":
        st.header("General Legal Info")
        st.session_state.current_case = None
        render_chat(None)

if __name__ == "__main__":
    main()
