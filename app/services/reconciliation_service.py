import logging
from app.utils.erp_parser import get_procurement_data

logger = logging.getLogger(__name__)

def reconcile_data(declared_row: dict, producer_id: str, month: str) -> dict:
    """
    Deterministic logic to compare declared vs procured data.
    Flags differences > 5%. NO LLM used here.
    """
    procured_data = get_procurement_data(producer_id, month)
    
    materials = [
        ("rigid", declared_row["rigid_kg"], procured_data["rigid"]),
        ("flexible", declared_row["flexible_kg"], procured_data["flexible"]),
        ("multilayer", declared_row["multilayer_kg"], procured_data["multilayer"])
    ]
    
    reconciliation_details = {}
    any_flagged = False
    
    for mat_name, decl_kg, proc_kg in materials:
        diff_kg = decl_kg - proc_kg
        
        if proc_kg > 0:
            diff_pct = abs(diff_kg) / proc_kg * 100.0
        elif decl_kg > 0:
            diff_pct = 100.0 # Procured 0 but declared something
        else:
            diff_pct = 0.0
            
        flagged = diff_pct > 5.0
        if flagged:
            any_flagged = True
            
        reconciliation_details[mat_name] = {
            "declared_kg": decl_kg,
            "procured_kg": proc_kg,
            "difference_kg": diff_kg,
            "difference_percent": round(diff_pct, 2),
            "flagged": flagged
        }
        
    return {
        "producer_id": producer_id,
        "month": month,
        "overall_status": "DISCREPANCY_FOUND" if any_flagged else "COMPLIANT",
        "details": reconciliation_details
    }
