from src.graph.state import DisputeState

def route_risk(state: DisputeState) -> str:
    """Directs the flow based on the risk evaluator's decision."""
    return state["routing_decision"]