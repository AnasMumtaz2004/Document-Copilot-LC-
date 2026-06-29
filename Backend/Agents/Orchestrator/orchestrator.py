from typing import TypedDict, List, Dict, Any

from langgraph.graph import StateGraph, START, END

import db
from Agents.Doc_Parser import Doc_Parser


class GraphState(TypedDict):
    run_id: str
    docs: List[Any]
    parsed_results: Dict[str, Dict[str, Any]]


def load_run(state):
    run_id = state["run_id"]
    docs = db.get_raw_documents(run_id)
    state["docs"] = docs
    return state


def parse_documents(state):
    docs = state["docs"]
    run_id = state["run_id"]

    results = {}
    for doc in docs:
        doc_id = doc["doc_id"]
        doc_type = doc["doc_type"]

        # Dynamic extraction — no schema needed
        fields = Doc_Parser.parse_document(doc)
        results[doc_id] = fields

        db.insert_parsed_document(run_id, doc_id, doc_type, fields)

    state["parsed_results"] = results
    db.update_run_status(run_id, "agent1_done")

    return state


# ---- Agent 2 (checker), Agent 3 (cross-doc), Agent 4 (report), HITL interrupt ----
# ---- all plug in after parse_documents. nothing built here on purpose. ----

graph = StateGraph(GraphState)
graph.add_node("load_run", load_run)
graph.add_node("parse_documents", parse_documents)

graph.add_edge(START, "load_run")
graph.add_edge("load_run", "parse_documents")
graph.add_edge("parse_documents", END)

app = graph.compile()


def run_graph(run_id):
    initial_state = {"run_id": run_id, "docs": [], "parsed_results": {}}
    final_state = app.invoke(initial_state)
    return final_state
