import json
import time
from anthropic import Anthropic

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import ANTHROPIC_API_KEY, MAIN_MODEL
from src.prompts.main_node_prompt import MAIN_NODE_SYSTEM_PROMPT
from src.tools.rag import retrieve
from src.tools.state_io import update_case, create_case, get_case, add_deadline, add_event
from src.tools.logger import log_node_call, call_with_retry
from src.nodes.analyser import analyser_node
from src.nodes.doc_generator import doc_generator_node
from src.nodes.verifier import verifier_node
from src.nodes.hearing_prep import hearing_prep_node

client = Anthropic(api_key=ANTHROPIC_API_KEY)

ALLOWED_UPDATE_FIELDS = {"procedural_stage", "user_role", "next_hearing_date", "next_hearing_purpose",
"key_facts", "system_observations", "handoff_recommended",
"handoff_reason", "dlsa_contact", "user_notes", "case_title",
"opposite_party_name", "court_name", "cnr_number"}

VALID_PROCEDURAL_STAGES = {"pre_filing", "pleadings", "evidence", "arguments", "judgment_reserved", "disposed"}
VALID_USER_ROLES = {"complainant", "accused", "petitioner", "respondent", "plaintiff", "defendant", "applicant"}
VALID_EVENT_TYPES = {"filing", "hearing", "order_received", "notice_received", "document_filed", "deadline_set", "handoff_triggered"}
VALID_EVENT_SOURCES = {"user_reported", "document_derived", "system_inferred"}

def _sanitize_procedural_stage(stage: str) -> str:
    """Map LLM-generated stage values to valid enum values."""
    if not stage:
        return "pre_filing"
    stage = stage.lower().replace(" ", "_").replace("-", "_")
    if stage in VALID_PROCEDURAL_STAGES:
        return stage
    if "pre" in stage or "filing" in stage or "notice" in stage:
        return "pre_filing"
    if "plead" in stage or "written" in stage:
        return "pleadings"
    if "evidence" in stage or "witness" in stage:
        return "evidence"
    if "argument" in stage or "hearing" in stage or "appeal" in stage:
        return "arguments"
    if "judgment" in stage or "reserved" in stage or "pending" in stage or "disposed" in stage:
        return "judgment_reserved"
    return "pre_filing"

def _sanitize_user_role(role: str) -> str:
    """Map LLM-generated user_role values to valid enum values."""
    if not role:
        return "applicant"
    role = role.lower().replace(" ", "_").replace("-", "_")
    if role in VALID_USER_ROLES:
        return role
    # Tenancy / landlord-tenant mappings
    if "landlord" in role or "lessor" in role or "owner" in role:
        return "plaintiff"
    if "tenant" in role or "lessee" in role or "renter" in role:
        return "defendant"
    # Common synonyms
    if "victim" in role or "aggrieved" in role:
        return "complainant"
    if "accuse" in role or "offender" in role:
        return "accused"
    if "petition" in role or "appeal" in role or "applic" in role or "claimant" in role:
        return "petitioner"
    if "respond" in role or "opposite" in role:
        return "respondent"
    if "plain" in role or "suer" in role:
        return "plaintiff"
    if "defend" in role:
        return "defendant"
    return "applicant"

def _sanitize_event_type(event_type: str) -> str:
    """Map LLM-generated event_type to valid enum values."""
    if not event_type:
        return "document_filed"
    event_type = event_type.lower().replace(" ", "_").replace("-", "_")
    if event_type in VALID_EVENT_TYPES:
        return event_type
    if "filing" in event_type or "filed" in event_type or "application" in event_type:
        return "filing"
    if "hearing" in event_type:
        return "hearing"
    if "order" in event_type:
        return "order_received"
    if "notice" in event_type:
        return "notice_received"
    if "deadline" in event_type:
        return "deadline_set"
    if "handoff" in event_type:
        return "handoff_triggered"
    return "document_filed"

def _sanitize_event_source(source: str) -> str:
    """Map LLM-generated source to valid enum values."""
    if not source:
        return "user_reported"
    source = source.lower().replace(" ", "_").replace("-", "_")
    if source in VALID_EVENT_SOURCES:
        return source
    if "document" in source or "derived" in source:
        return "document_derived"
    if "system" in source or "inferred" in source:
        return "system_inferred"
    return "user_reported"


def main_node(state: dict) -> dict:
    user_message = state.get("user_message", "")
    parsed_text = state.get("parsed_text", "")
    case_state = state.get("case_state", {})
    case_id = state.get("case_id")
    working_facts = state.get("working_facts", {})
    
    # 1. Retrieve from RAG
    t0 = time.time()
    query = user_message
    if case_state:
        query = f"procedure statutory requirements {case_state.get('case_type', '')} {case_state.get('procedural_stage', '')} " + query
    elif "138" in user_message or "cheque" in user_message.lower():
        query = "Section 138 NI Act notice reply procedure " + query
        
    if parsed_text:
        query += " " + parsed_text[:500]
    retrievals = retrieve(query, k=5)
    log_node_call("RAG", f"query={query[:100]}", f"results={len(retrievals)}", (time.time()-t0)*1000)
    
    state["retrievals"] = retrievals
    
    # 2. Call Analyser
    t0 = time.time()
    analyser_result = analyser_node(state)
    analyser_output = analyser_result.get("analyser_output")
    log_node_call("Analyser", f"msg={user_message[:100]}", 
                  f"actions={len(analyser_output.recommended_actions) if analyser_output else 0}", 
                  (time.time()-t0)*1000)
    
    if analyser_output and hasattr(analyser_output, 'extracted_facts') and analyser_output.extracted_facts:
        working_facts.update(analyser_output.extracted_facts)
    
    needs_draft = False
    draft_template = None
    needs_hearing_prep = False
    ui_chips = []
    generated_draft = None
    verifier_output = None
    hearing_brief = None
    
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
                    
                    # Fix potential LLM omissions/formatting issues
                    if "user_role" not in case_data:
                        case_data["user_role"] = "applicant"
                    else:
                        case_data["user_role"] = _sanitize_user_role(case_data["user_role"])
                    if "case_type" not in case_data:
                        case_data["case_type"] = "other"
                    else:
                        valid_types = ["s138", "consumer", "money_recovery", "tenancy", "maintenance", "rti", "mact", "family_13b", "other"]
                        if case_data["case_type"].lower() not in valid_types:
                            if "138" in case_data["case_type"].lower() or "cheque" in case_data["case_type"].lower():
                                case_data["case_type"] = "s138"
                            else:
                                case_data["case_type"] = "other"
                        else:
                            case_data["case_type"] = case_data["case_type"].lower()
                    case_data["procedural_stage"] = _sanitize_procedural_stage(case_data.get("procedural_stage"))
                    if "case_title" not in case_data:
                        case_data["case_title"] = "New Legal Matter"
                    
                    try:
                        case_id = create_case(case_data, status=status)
                        state["case_id"] = case_id
                        case_title = case_data.get("case_title", "New Case")
                        ui_chips.append({"label": f"Created case: {case_title} — ✏️ edit / ✗ remove", "action": "none"})
                    except Exception as e:
                        print(f"DEBUG: Error creating case: {e}")
            
            # Auto-update state for non-confirmation actions
            if case_id and not action.needs_confirmation:
                if action.action_type == "update_posture":
                    valid_details = {k: v for k, v in action.details.items() if k in ALLOWED_UPDATE_FIELDS}
                    if "procedural_stage" in valid_details:
                        valid_details["procedural_stage"] = _sanitize_procedural_stage(valid_details["procedural_stage"])
                    if "user_role" in valid_details:
                        valid_details["user_role"] = _sanitize_user_role(valid_details["user_role"])
                    if valid_details:
                        update_case(case_id, valid_details)
                elif action.action_type == "add_deadline":
                    deadline_data = {
                        "due_date": action.details.get("due_date"),
                        "description": action.details.get("description") or "Deadline",
                        "source": action.details.get("source") or "user_reported"
                    }
                    if deadline_data["due_date"]:
                        if isinstance(deadline_data["due_date"], str):
                            from datetime import datetime
                            try:
                                deadline_data["due_date"] = datetime.fromisoformat(deadline_data["due_date"]).date()
                            except ValueError:
                                pass
                    from datetime import date as dt_date
                    if isinstance(deadline_data["due_date"], dt_date):
                        add_deadline(case_id, deadline_data)
                        ui_chips.append({"label": f"Added deadline: {deadline_data['description']} on {deadline_data['due_date']}", "action": "none"})
                    else:
                        print(f"Skipped add_deadline due to invalid due_date: {deadline_data['due_date']}")
                elif action.action_type == "add_event":
                    event_data = {
                        "event_date": action.details.get("event_date"),
                        "event_type": _sanitize_event_type(action.details.get("event_type")),
                        "description": action.details.get("description") or "Event",
                        "source": _sanitize_event_source(action.details.get("source")),
                        "confirmed_by_user": not action.needs_confirmation
                    }
                    if event_data["event_date"]:
                        if isinstance(event_data["event_date"], str):
                            from datetime import datetime
                            try:
                                event_data["event_date"] = datetime.fromisoformat(event_data["event_date"]).date()
                            except ValueError:
                                pass
                    from datetime import date as dt_date
                    if isinstance(event_data["event_date"], dt_date):
                        add_event(case_id, event_data)
                    else:
                        print(f"Skipped add_event due to invalid event_date: {event_data['event_date']}")
                elif action.action_type == "request_user_input":
                    ui_chips.append({"label": action.details.get("question", "Need more info"), "action": "none"})

    # Persist working facts into the case's key_facts field
    if case_id and working_facts:
        existing_case = get_case(case_id) or case_state
        if existing_case:
            existing_key_facts = existing_case.get("key_facts", {})
            if existing_key_facts is None:
                existing_key_facts = {}
            merged_facts = {**existing_key_facts, **working_facts}
            update_case(case_id, {"key_facts": merged_facts})
            
    # Trigger hearing prep if hearing is within 48 hours OR user explicitly asked
    from datetime import date, timedelta
    if case_state and case_state.get("next_hearing_date"):
        hearing_date = case_state["next_hearing_date"]
        if isinstance(hearing_date, str):
            from datetime import datetime
            try:
                hearing_date = datetime.fromisoformat(hearing_date).date()
            except ValueError:
                hearing_date = None
        if hearing_date and (hearing_date - date.today()).days <= 2:
            needs_hearing_prep = True

    hearing_keywords = ["hearing prep", "prepare for hearing", "what to bring", "what to expect"]
    if any(kw in user_message.lower() for kw in hearing_keywords):
        needs_hearing_prep = True
        
    # Drafting takes priority over hearing prep for the same turn
    if needs_draft:
        needs_hearing_prep = False

    # 3. Inline call: Document Generator → Verifier (if draft needed)
    if needs_draft and draft_template:
        t0 = time.time()
        draft_state = {**state, "draft_template": draft_template, "working_facts": working_facts}
        draft_result = doc_generator_node(draft_state)
        generated_draft = draft_result.get("generated_draft")
        log_node_call("DocGenerator", f"template={draft_template}", 
                      f"draft={'OK' if generated_draft else 'FAILED'}", (time.time()-t0)*1000)
        
        if generated_draft:
            t0 = time.time()
            verifier_state = {**state, "generated_draft": generated_draft}
            verifier_result = verifier_node(verifier_state)
            verifier_output = verifier_result.get("verifier_output")
            log_node_call("Verifier", f"template={draft_template}", 
                          f"passed={verifier_output.passed if verifier_output else 'N/A'}", (time.time()-t0)*1000)

    # 4. Inline call: Hearing Prep (if needed)
    if needs_hearing_prep:
        t0 = time.time()
        hearing_result = hearing_prep_node(state)
        hearing_brief = hearing_result.get("hearing_brief")
        log_node_call("HearingPrep", "case_state", f"brief={'OK' if hearing_brief else 'NONE'}", (time.time()-t0)*1000)

    # 5. Compose final reply via LLM
    citations = analyser_output.citations if analyser_output else []
    
    context = {
        "user_message": user_message,
        "chat_history": state.get("chat_history", []),
        "working_facts": working_facts,
        "analyser_output": analyser_output.model_dump() if analyser_output else {},
        "generated_draft": generated_draft.model_dump() if generated_draft else None,
        "verifier_output": verifier_output.model_dump() if verifier_output else None,
        "hearing_brief": hearing_brief
    }
    
    t0 = time.time()
    try:
        def _compose_reply():
            return client.messages.create(
                model=MAIN_MODEL,
                max_tokens=4096,
                system=MAIN_NODE_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": json.dumps(context, default=str)}]
            )
        response = call_with_retry(_compose_reply)
        final_reply = response.content[0].text
    except Exception as e:
        print(f"Main Node Reply Error: {e}")
        final_reply = "I encountered an error processing your request. Please try again."
    log_node_call("MainNode_Reply", f"msg={user_message[:80]}", f"reply={final_reply[:80]}", (time.time()-t0)*1000)
    
    return {
        "analyser_output": analyser_output,
        "retrievals": retrievals,
        "needs_draft": needs_draft,
        "draft_template": draft_template,
        "needs_hearing_prep": needs_hearing_prep,
        "generated_draft": generated_draft,
        "verifier_output": verifier_output,
        "hearing_brief": hearing_brief,
        "final_reply": final_reply,
        "citations": [c.model_dump() for c in citations],
        "ui_chips": ui_chips,
        "working_facts": working_facts,
        "case_id": case_id
    }
