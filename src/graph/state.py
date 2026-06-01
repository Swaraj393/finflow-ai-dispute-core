from typing import Annotated, Optional, List, Dict
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
import operator

class DisputeDetails(BaseModel):
    merchant_id: str = Field(description="Unique identifier for the merchant")
    transaction_id: str = Field(description="Target transaction reference ID")
    amount: float = Field(description="Dispute value in absolute terms")

class DisputeState(TypedDict):
    raw_ticket: str
    dispute_details: Optional[DisputeDetails]
    merchant_history: Optional[Dict]
    
    # operator.add ensures agents APPEND logs, rather than overwriting each other
    audit_logs: Annotated[List[str], operator.add]
    
    risk_score: Optional[float]
    routing_decision: Optional[str]
    human_override: Optional[str]
    final_resolution: Optional[str]