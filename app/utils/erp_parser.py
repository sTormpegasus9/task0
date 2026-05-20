import csv
import logging
import os
from app.config import get_settings

logger = logging.getLogger(__name__)

def get_procurement_data(producer_id: str, month: str) -> dict[str, float]:
    """
    Reads the mock ERP CSV and returns the procured kilograms for the given producer and month.
    Returns a dict with keys: 'rigid', 'flexible', 'multilayer'.
    If no records found, returns 0.0 for all.
    """
    settings = get_settings()
    file_path = settings.ERP_CSV_PATH
    
    result = {"rigid": 0.0, "flexible": 0.0, "multilayer": 0.0}
    
    if not os.path.exists(file_path):
        logger.error(f"ERP CSV file not found at {file_path}")
        return result

    try:
        with open(file_path, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("producer_id") == producer_id and row.get("month") == month:
                    mat_type = row.get("material_type", "").lower()
                    procured_kg = float(row.get("procured_kg", 0.0))
                    
                    if mat_type in result:
                        result[mat_type] += procured_kg
                        
    except Exception as e:
        logger.error(f"Error parsing ERP CSV: {e}")
        
    return result
