import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field
from psycopg_pool import ConnectionPool
from dotenv import load_dotenv

from src.graph.workflow import build_production_graph

load_dotenv()

# Global reference holding our compiled state machine app
graph_app = None
db_pool = None

# ==========================================
# 1. LIFECYCLE MANAGEMENT (Production Pool)
# ==========================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manages the startup and shutdown lifecycles of the application server.
    Ensures database pool connections are cleanly allocated and terminated.
    """
    global graph_app, db_pool
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("CRITICAL: DATABASE_URL environment variable is missing.")
    
    print("⏳ [System Initialization] Connecting to PostgreSQL Connection Pool...")
    # Initialize the managed pooling engine across our worker threads
    db_pool = ConnectionPool(conninfo=db_url, max_size=20, open=True)
    
    # Hand the open pool to the graph builder to assemble our checkpointers
    graph_app = build_production_graph(db_pool)
    print("✅ [System Initialization] PostgreSQL State Tables verified. API Ready.")
    
    yield  # --- Server sits here and processes incoming web traffic ---
    
    print("🔌 [System Shutdown] Closing PostgreSQL connection handles safely...")
    db_pool.close()


# Initialize the core FastAPI Application
app = FastAPI(
    title="FinFlow Enterprise AI Dispute Core",
    version="1.0.0",
    lifespan=lifespan
)


# 2. DATA UTILITY CONTRACTS (Pydantic schemas)

class SubmitTicketRequest(BaseModel):
    ticket_id: str = Field(..., example="ticket_2026_9948")
    raw_ticket: str = Field(..., example="I need a refund for MERCH-77. TXN-99882.")

class ProcessReviewRequest(BaseModel):
    ticket_id: str = Field(..., example="ticket_2026_9948")
    manager_decision: str = Field(..., example="APPROVE")


# 3. PRODUCTION ENDPOINTS

@app.post("/api/v1/disputes/process", status_code=status.HTTP_200_OK)
async def process_new_ticket(payload: SubmitTicketRequest):
    """
    ENDPOINT 1: Receives webhooks/customer emails, runs them through the AI pipeline,
    and returns a structured status indicating whether it completed or paused for a human.
    """
    config = {"configurable": {"thread_id": payload.ticket_id}}
    initial_state = {"raw_ticket": payload.raw_ticket}
    
    try:
        print(f"\n [API POST] Received ticket: {payload.ticket_id}. Running AI Pipeline...")
        
        # Execute the graph until completion or until hitting the compiled 'interrupt_before' gate
        for event in graph_app.stream(initial_state, config, stream_mode="values"):
            pass
            
        # Inspect the state after processing completes or interrupts
        current_state = graph_app.get_state(config)
        next_steps = current_state.next
        
        # Check if the graph triggered the human interrupt rule
        if "human_review" in next_steps:
            print(f"⏸️ [API POST] Ticket {payload.ticket_id} hit human_review gate. Persisting state.")
            return {
                "ticket_id": payload.ticket_id,
                "status": "PAUSED_FOR_REVIEW",
                "message": "AI completed preliminary auditing. This transaction requires human authorization.",
                "audit_logs": current_state.values.get("audit_logs", [])
            }
            
        # If it bypassed human review completely (Auto-Approve or Auto-Deny cases)
        return {
            "ticket_id": payload.ticket_id,
            "status": "COMPLETED",
            "resolution": current_state.values.get("final_resolution", "Unknown"),
            "audit_logs": current_state.values.get("audit_logs", [])
        }
        
    except Exception as e:
        print(f"💥 [API ERROR] Fatal tracking issue inside engine process: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=f"Internal agent processing error: {str(e)}"
        )


@app.post("/api/v1/disputes/review", status_code=status.HTTP_200_OK)
async def submit_manager_review(payload: ProcessReviewRequest):
    """
    ENDPOINT 2: Triggered by user interaction on a backend UI/dashboard.
    Re-opens the specific execution thread from PostgreSQL, applies the human's command,
    and releases the graph execution brake.
    """
    config = {"configurable": {"thread_id": payload.ticket_id}}
    decision = payload.manager_decision.strip().upper()
    
    if decision not in ["APPROVE", "DENY"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Invalid managerial decision parameter. Must be 'APPROVE' or 'DENY'."
        )
        
    try:
        print(f"\n👤 [API POST] Admin Override Received for {payload.ticket_id}. Injecting: {decision}")
        
        # 1. Fetch the state from PostgreSQL to verify it exists and is actually paused
        current_state = graph_app.get_state(config)
        if not current_state.next:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This dispute thread is either closed or does not exist."
            )
            
        if "human_review" not in current_state.next:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"This dispute thread is not awaiting human review. Current step: {current_state.next}"
            )
            
        # 2. Inject human's response data directly into the node state container
        graph_app.update_state(config, {"human_override": decision}, as_node="human_review")
        
        # 3. Resume the conveyor belt. Passing 'None' alerts LangGraph to resume right from its Postgres snapshot.
        for event in graph_app.stream(None, config, stream_mode="values"):
            pass
            
        # Retrieve the post-resume finalized state
        final_state = graph_app.get_state(config)
        
        return {
            "ticket_id": payload.ticket_id,
            "status": "COMPLETED",
            "resolution": final_state.values.get("final_resolution", "Resolved by Override"),
            "audit_logs": final_state.values.get("audit_logs", [])
        }
        
    except HTTPException as http_exc:
        raise http_exc
    except Exception as e:
        print(f"💥 [API ERROR] Failed to resume transaction context: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Resumption engine failure: {str(e)}"
        )