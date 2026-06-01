from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore
from psycopg_pool import ConnectionPool

from src.graph.state import DisputeState
from src.graph.nodes import (
    triage, audit, risk_eval, auto_approve, auto_deny, 
    human_review, process_hitl, update_long_term_memory, finalize
)
from src.graph.edges import route_risk

def build_production_graph(connection_pool: ConnectionPool):
    builder = StateGraph(DisputeState)

    builder.add_node("triage", triage)
    builder.add_node("audit", audit)
    builder.add_node("risk_eval", risk_eval)
    builder.add_node("auto_approve", auto_approve)
    builder.add_node("auto_deny", auto_deny)
    builder.add_node("human_review", human_review)
    builder.add_node("process_hitl", process_hitl)
    builder.add_node("update_memory", update_long_term_memory) 
    builder.add_node("finalize", finalize)

    builder.add_edge(START, "triage")
    builder.add_edge("triage", "audit")
    builder.add_edge("audit", "risk_eval")
    
    builder.add_conditional_edges(
        "risk_eval", route_risk, 
        {"auto_approve": "auto_approve", "auto_deny": "auto_deny", "human_review": "human_review"}
    )

    builder.add_edge("auto_approve", "update_memory")
    builder.add_edge("auto_deny", "update_memory")
    builder.add_edge("human_review", "process_hitl")
    builder.add_edge("process_hitl", "update_memory")
    
    builder.add_edge("update_memory", "finalize")
    builder.add_edge("finalize", END)

    # Initialize Production Databases
    checkpointer = PostgresSaver(connection_pool)
    global_store = PostgresStore(connection_pool)
    
    # Auto-create SQL tables if they don't exist
    checkpointer.setup()
    global_store.setup()
    
    graph = builder.compile(
        checkpointer=checkpointer,
        store=global_store,        
        interrupt_before=["human_review"] 
    )
    
    return graph