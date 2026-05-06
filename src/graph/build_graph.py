from typing import TypedDict, Optional, List, Dict, Any
from langgraph.graph import StateGraph, END
from src.models.analyser_output import AnalyserOutput
from src.models.generator_output import GeneratorOutput
from src.models.verifier_output import VerifierOutput

from src.nodes.main_node import main_node

class GraphState(TypedDict):
    user_message: str
    chat_history: list[dict]
    uploaded_file_path: Optional[str]
    parsed_text: Optional[str]
    case_id: Optional[str]
    case_state: Optional[dict]
    working_facts: dict
    retrievals: List[dict]
    analyser_output: Optional[AnalyserOutput]
    needs_draft: bool
    draft_template: Optional[str]
    generated_draft: Optional[GeneratorOutput]
    verifier_output: Optional[VerifierOutput]
    needs_hearing_prep: bool
    hearing_brief: Optional[str]
    final_reply: str
    citations: list
    ui_chips: list

def build_graph():
    workflow = StateGraph(GraphState)
    
    # Main Node is the sole orchestrator — it calls all other nodes inline
    workflow.add_node("main_node", main_node)
    
    workflow.set_entry_point("main_node")
    workflow.add_edge("main_node", END)
    
    return workflow.compile()

graph = build_graph()
