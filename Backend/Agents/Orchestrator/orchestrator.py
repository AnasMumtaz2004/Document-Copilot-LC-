from typing import TypedDict, List, Dict, Any

from langgraph.graph import StateGraph, START, END

import db
from Agents.Doc_Parser import config
from Agents.Doc_Parser.graph import build_doc_parser_subgraph


class GraphState(TypedDict):
    run_id: str
    docs: List[Any]
    parsed_results: Dict[str, Dict[str, Any]]


doc_parser_graph = build_doc_parser_subgraph()
lc_schema = config.get_schema()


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

        parse_state = {
            "doc": dict(doc),
            "schema": lc_schema,
            "raw_text": "",
            "ocr_used": False,
            "target_fields": [],
            "raw_values": {},
            "validation_errors": [],
            "fields": {},
            "retry_count": 0,
            "valid": False,
            "parse_failed": False
        }

        final_state = doc_parser_graph.invoke(parse_state)
        fields = final_state.get("fields", {})
        results[doc_id] = fields

        db.insert_parsed_document(run_id, doc_id, doc_type, fields)

    state["parsed_results"] = results
    return state


import json

def run_checker(state):
    run_id = state["run_id"]
    
    # Update status to checker at start of checker run
    db.update_run_status(run_id, "checker")

    # Get parsed documents from DB to build the parsed_docs dictionary
    parsed_rows = db.get_parsed_documents(run_id)
    parsed_docs = {}
    for row in parsed_rows:
        doc_type = row["doc_type"]
        try:
            fields = json.loads(row["fields_json"])
        except Exception:
            fields = {}
        parsed_docs[doc_type] = fields
        
    # Load lc_terms (which is parsed_docs.get("lc_terms", {}))
    lc_terms = parsed_docs.get("lc_terms", {})
    
    # Invoke the checker subgraph
    from Agents.Internal_Checker.graph import build_internal_checker_subgraph
    checker_subgraph = build_internal_checker_subgraph()
    
    checker_state = {
        "run_id": run_id,
        "parsed_docs": parsed_docs,
        "lc_terms": lc_terms,
        "schema": lc_schema,
        "issues": [],
        "lc_ok": True,
        "ambiguous_pairs": [],
        "blocked": False
    }
    
    checker_subgraph.invoke(checker_state)
    return state


# ---- Agent 2 (checker), Agent 3 (cross-doc), Agent 4 (report), HITL interrupt ----
# ---- all plug in after parse_documents. nothing built here on purpose. ----

graph = StateGraph(GraphState)
graph.add_node("load_run", load_run)
graph.add_node("parse_documents", parse_documents)
graph.add_node("run_checker", run_checker)

graph.add_edge(START, "load_run")
graph.add_edge("load_run", "parse_documents")
graph.add_edge("parse_documents", "run_checker")
graph.add_edge("run_checker", END)

app = graph.compile()


def run_graph(run_id):
    initial_state = {"run_id": run_id, "docs": [], "parsed_results": {}}
    final_state = app.invoke(initial_state)
    return final_state
