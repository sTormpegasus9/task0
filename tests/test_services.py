"""
Unit tests for core service logic — deterministic, no LLM calls.
Tests reconciliation math and ERP parser independently.
"""
import pytest
import os
import tempfile
from app.services.reconciliation_service import reconcile_data
from app.utils.erp_parser import get_procurement_data


# ========================
# Reconciliation Service
# ========================

class TestReconciliationService:
    """Tests for the deterministic reconciliation logic."""

    def test_compliant_within_threshold(self):
        """When declared and procured differ by <5%, status should be COMPLIANT."""
        declared = {
            "rigid_kg": 11800.0,
            "flexible_kg": 9100.0,
            "multilayer_kg": 3150.0,
        }
        # Mock ERP returns exact match via monkey-patching
        result = reconcile_data(declared, "GP-001", "2025-01")
        assert result["producer_id"] == "GP-001"
        assert result["month"] == "2025-01"
        # Since ERP has exact 11800/9100/3150 for GP-001/2025-01, 0% diff = COMPLIANT
        assert result["overall_status"] == "COMPLIANT"
        assert result["details"]["rigid"]["flagged"] is False

    def test_discrepancy_over_5_percent(self):
        """When declared differs by >5% from procured, should flag DISCREPANCY."""
        declared = {
            "rigid_kg": 15000.0,  # Huge difference from ERP's 11800
            "flexible_kg": 9100.0,
            "multilayer_kg": 3150.0,
        }
        result = reconcile_data(declared, "GP-001", "2025-01")
        assert result["overall_status"] == "DISCREPANCY_FOUND"
        assert result["details"]["rigid"]["flagged"] is True
        assert result["details"]["rigid"]["difference_percent"] > 5.0

    def test_zero_procured_with_declaration(self):
        """If producer not in ERP (0 procured) but declares something, should flag 100%."""
        declared = {
            "rigid_kg": 1000.0,
            "flexible_kg": 500.0,
            "multilayer_kg": 200.0,
        }
        result = reconcile_data(declared, "UNKNOWN-PRODUCER", "2025-01")
        assert result["overall_status"] == "DISCREPANCY_FOUND"
        for mat in result["details"].values():
            assert mat["procured_kg"] == 0.0
            assert mat["difference_percent"] == 100.0
            assert mat["flagged"] is True

    def test_zero_both_declared_and_procured(self):
        """If both are zero, should be COMPLIANT with 0% diff."""
        declared = {
            "rigid_kg": 0.0,
            "flexible_kg": 0.0,
            "multilayer_kg": 0.0,
        }
        result = reconcile_data(declared, "UNKNOWN-PRODUCER", "2025-01")
        assert result["overall_status"] == "COMPLIANT"
        for mat in result["details"].values():
            assert mat["difference_percent"] == 0.0
            assert mat["flagged"] is False

    def test_reconciliation_detail_structure(self):
        """Verify the output structure contains all required fields."""
        declared = {
            "rigid_kg": 11800.0,
            "flexible_kg": 9100.0,
            "multilayer_kg": 3150.0,
        }
        result = reconcile_data(declared, "GP-001", "2025-01")
        for mat_name in ["rigid", "flexible", "multilayer"]:
            detail = result["details"][mat_name]
            assert "declared_kg" in detail
            assert "procured_kg" in detail
            assert "difference_kg" in detail
            assert "difference_percent" in detail
            assert "flagged" in detail


# ========================
# ERP Parser
# ========================

class TestERPParser:
    """Tests for the ERP CSV parser."""

    def test_valid_producer_month_lookup(self):
        """Should return correct procurement data for known producer/month."""
        data = get_procurement_data("GP-001", "2025-01")
        assert data["rigid"] == 11800.0
        assert data["flexible"] == 9100.0
        assert data["multilayer"] == 3150.0

    def test_unknown_producer_returns_zeros(self):
        """Unknown producer should return all zeros."""
        data = get_procurement_data("NONEXISTENT", "2025-01")
        assert data["rigid"] == 0.0
        assert data["flexible"] == 0.0
        assert data["multilayer"] == 0.0

    def test_unknown_month_returns_zeros(self):
        """Valid producer but wrong month should return zeros."""
        data = get_procurement_data("GP-001", "2099-12")
        assert data["rigid"] == 0.0
        assert data["flexible"] == 0.0
        assert data["multilayer"] == 0.0

    def test_second_month_data(self):
        """Should correctly return Feb 2025 data for GP-001."""
        data = get_procurement_data("GP-001", "2025-02")
        assert data["rigid"] == 12500.0
        assert data["flexible"] == 9800.0
        assert data["multilayer"] == 3400.0
