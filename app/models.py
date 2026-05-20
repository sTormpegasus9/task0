from pydantic import BaseModel, Field
from typing import Optional


# Month validation regex for YYYY-MM
MONTH_REGEX = r"^\d{4}-(0[1-9]|1[0-2])$"


class DeclaredQuantities(BaseModel):
    rigid_plastic: float = Field(..., ge=0.0, description="Rigid plastic introduced (kg)")
    flexible_plastic: float = Field(..., ge=0.0, description="Flexible plastic introduced (kg)")
    multilayer_plastic: float = Field(..., ge=0.0, description="Multilayer plastic introduced (kg)")


class DeclarationRequest(BaseModel):
    """
    Request payload for submitting plastic declarations.
    Follows strict deterministic validation with zero LLM reliance.
    """
    producer_id: str = Field(..., min_length=1, description="Unique identifier for the producer")
    month: str = Field(..., pattern=MONTH_REGEX, description="Month of declaration in YYYY-MM format")
    declared_quantities_kg: DeclaredQuantities


class DeclarationResponse(BaseModel):
    """
    Response payload for a successfully created declaration.
    """
    record_id: str
    producer_id: str
    month: str
    declared_quantities_kg: dict[str, float]
    total_plastic_kg: float
    created_at: str


class QuestionRequest(BaseModel):
    question: str = Field(..., min_length=5, description="Question about EPR rules")


class Citation(BaseModel):
    source: str
    section: str
    relevant_text: str


class AnswerResponse(BaseModel):
    question: str
    answer: str
    citations: list[Citation]
    confidence_note: str


# --- Summary / Reconciliation Response Models ---

class MaterialReconciliation(BaseModel):
    """Reconciliation detail for a single material type."""
    declared_kg: float
    procured_kg: float
    difference_kg: float
    difference_percent: float
    flagged: bool


class ReconciliationResult(BaseModel):
    """Full reconciliation result across all material types."""
    producer_id: str
    month: str
    overall_status: str  # COMPLIANT or DISCREPANCY_FOUND
    details: dict[str, MaterialReconciliation]


class SummaryResponse(BaseModel):
    """Typed response for the /summary endpoint."""
    reconciliation_data: ReconciliationResult
    llm_narrative: str
