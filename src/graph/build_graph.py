from typing import TypedDict, Optional, List, Dict, Any
from langgraph.graph import StateGraph, END
from src.models.analyser_output import AnalyserOutput
from src.models.generator_output import GeneratorOutput
from src.models.verifier_output import VerifierOutput

from src.nodes.main_node import main_node
from src.nodes.doc_generator import doc_generator_node
from src.nodes.verifier import verifier_node
from src.nodes.hearing_prep import hearing_prep_node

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
    
    workflow.add_node("main_node", main_node)
    workflow.add_node("doc_generator", doc_generator_node)
    workflow.add_node("verifier", verifier_node)
    workflow.add_node("hearing_prep", hearing_prep_node)
    
    # Conditional edge routing logic
    def route_from_main(state: GraphState):
        if state.get("needs_draft"):
            return "doc_generator"
        if state.get("needs_hearing_prep"):
            return "hearing_prep"
        return END
        
    workflow.set_entry_point("main_node")
    workflow.add_conditional_edges("main_node", route_from_main, {
        "doc_generator": "doc_generator",
        "hearing_prep": "hearing_prep",
        END: END
    })
    
    # doc_generator always goes to verifier
    workflow.add_edge("doc_generator", "verifier")
    # verifier ends the graph
    workflow.add_edge("verifier", END)
    # hearing prep ends the graph
    workflow.add_edge("hearing_prep", END)
    
    return workflow.compile()

graph = build_graph()
