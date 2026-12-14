"""Auditable financial validation and unit normalization engine (Phase 5B).

Ensures extracted or ingested financial records:
1. Normalize heterogeneous Indian filing units (INR Million, INR Lakh, INR Crore)
   into INR_CRORE while preserving original_unit, unit_conversion_note, and
   original_values.
2. Perform deterministic arithmetic and domain consistency checks.
3. Detect duplicate or conflicting figures against already-verified DB rows and
   assign an explicit validation_status ('verified', 'needs_review', 'rejected').
4. Never silently overwrite existing verified records.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from src.company.models import FinancialStatementRecord, ValidationStatus

# Monetary fields that scale linearly with currency unit (excludes percentage/ratio fields)
MONETARY_FIELDS: Tuple[str, ...] = (
    "revenue",
    "operating_profit",
    "finance_cost",
    "profit_before_tax",
    "net_profit",
    "total_assets",
    "total_equity",
    "current_assets",
    "current_liabilities",
    "non_current_liabilities",
    "total_debt",
    "operating_cash_flow",
    "capex",
    "net_interest_income",
    "total_deposits",
    "total_advances",
)

_UNIT_DIVISORS_TO_CRORE: Dict[str, Tuple[float, str]] = {
    "INR_CRORE": (1.0, "Already reported in INR Crore (no scaling applied)."),
    "INR_MILLION": (10.0, "Divided by 10 to convert INR Million -> INR Crore."),
    "INR_LAKH": (100.0, "Divided by 100 to convert INR Lakh -> INR Crore."),
    "INR_THOUSAND": (10_000.0, "Divided by 10,000 to convert INR Thousand -> INR Crore."),
    "INR_RUPEE": (10_000_000.0, "Divided by 10,000,000 to convert INR -> INR Crore."),
}


@dataclass
class ValidationOutcome:
    record: FinancialStatementRecord
    status: ValidationStatus
    issues: List[str]
    conflict_with_existing: bool = False


def normalize_financial_units(
    record: FinancialStatementRecord,
    *,
    source_unit: Optional[str] = None,
) -> FinancialStatementRecord:
    """Normalize monetary fields to INR_CRORE while preserving original values and units."""
    raw_unit = (source_unit or record.original_unit or record.currency_unit or "INR_CRORE").strip().upper()
    alias_map = {
        "CRORE": "INR_CRORE",
        "CRORES": "INR_CRORE",
        "INR CRORE": "INR_CRORE",
        "INR_CRORES": "INR_CRORE",
        "MILLION": "INR_MILLION",
        "MILLIONS": "INR_MILLION",
        "INR MILLION": "INR_MILLION",
        "INR_MILLIONS": "INR_MILLION",
        "LAKH": "INR_LAKH",
        "LAKHS": "INR_LAKH",
        "INR LAKH": "INR_LAKH",
        "THOUSAND": "INR_THOUSAND",
        "INR THOUSAND": "INR_THOUSAND",
        "RUPEE": "INR_RUPEE",
        "RUPEES": "INR_RUPEE",
        "INR": "INR_RUPEE",
    }
    canon_unit = alias_map.get(raw_unit, raw_unit)

    if canon_unit not in _UNIT_DIVISORS_TO_CRORE:
        # Unknown/foreign unit (e.g. USD_MILLION): preserve verbatim and mark needs_review
        return record.model_copy(
            update={
                "original_unit": canon_unit,
                "unit_conversion_note": f"Unsupported/unconverted unit '{canon_unit}'; requires manual review.",
                "validation_status": "needs_review",
                "validation_notes": f"Unit '{canon_unit}' could not be normalized to INR_CRORE automatically.",
            }
        )

    divisor, conversion_note = _UNIT_DIVISORS_TO_CRORE[canon_unit]
    preserved_raw: Dict[str, Any] = dict(record.original_values or {})
    updates: Dict[str, Any] = {}

    for field_name in MONETARY_FIELDS:
        val = getattr(record, field_name)
        if val is not None:
            if field_name not in preserved_raw:
                preserved_raw[field_name] = val
            if divisor != 1.0:
                updates[field_name] = round(float(val) / divisor, 2)

    if divisor == 1.0 and not preserved_raw:
        # Even for INR_CRORE, snapshot key reported figures when explicitly requested
        preserved_raw = {
            f: getattr(record, f)
            for f in MONETARY_FIELDS
            if getattr(record, f) is not None
        }

    return record.model_copy(
        update={
            **updates,
            "currency_unit": "INR_CRORE",
            "original_unit": canon_unit,
            "unit_conversion_note": record.unit_conversion_note or conversion_note,
            "original_values": preserved_raw,
        }
    )


def detect_conflicting_fields(
    candidate: FinancialStatementRecord,
    existing_verified: FinancialStatementRecord,
    rel_tolerance: float = 0.005,
) -> List[str]:
    """Compare overlapping numeric fields against an existing verified record."""
    conflicts: List[str] = []
    if candidate.currency_unit != existing_verified.currency_unit:
        conflicts.append(
            f"currency_unit mismatch ({candidate.currency_unit} vs verified {existing_verified.currency_unit})"
        )
        return conflicts

    fields_to_check = MONETARY_FIELDS + (
        "gross_npa_pct",
        "net_npa_pct",
        "capital_adequacy_ratio_pct",
        "casa_ratio_pct",
        "net_interest_margin_pct",
    )
    for field_name in fields_to_check:
        new_val = getattr(candidate, field_name)
        old_val = getattr(existing_verified, field_name)
        if new_val is None or old_val is None:
            continue
        denom = max(abs(float(old_val)), 1.0)
        if abs(float(new_val) - float(old_val)) / denom > rel_tolerance:
            conflicts.append(
                f"{field_name}: incoming={new_val} vs verified={old_val}"
            )
    return conflicts


def validate_financial_statement(
    record: FinancialStatementRecord,
    *,
    existing_verified: Optional[FinancialStatementRecord] = None,
    is_banking_entity: bool = False,
    source_unit: Optional[str] = None,
) -> ValidationOutcome:
    """Validate units, arithmetic totals, provenance, and conflicts without silent overwrites."""
    normalized = normalize_financial_units(record, source_unit=source_unit)
    issues: List[str] = []
    rejected_reasons: List[str] = []

    if normalized.validation_status == "needs_review" and normalized.validation_notes:
        issues.append(normalized.validation_notes)

    # 1. Provenance completeness check
    if not (normalized.source_name or "").strip():
        rejected_reasons.append("Missing required source_name provenance.")
    if not (normalized.document_reference or "").strip():
        rejected_reasons.append("Missing required document_reference provenance.")
    if not (normalized.reporting_period or "").strip():
        rejected_reasons.append("Missing required reporting_period.")

    # 2. Non-negative domain checks
    for pos_field in ("revenue", "total_assets", "total_deposits", "total_advances", "capex"):
        val = getattr(normalized, pos_field)
        if val is not None and val < 0:
            rejected_reasons.append(f"{pos_field} cannot be negative ({val}).")

    if rejected_reasons:
        final_rec = normalized.model_copy(
            update={
                "validation_status": "rejected",
                "validation_notes": "; ".join(rejected_reasons),
            }
        )
        return ValidationOutcome(
            record=final_rec,
            status="rejected",
            issues=rejected_reasons,
            conflict_with_existing=False,
        )

    # 3. Arithmetic & regulatory asset-quality consistency checks
    if normalized.gross_npa_pct is not None and normalized.net_npa_pct is not None:
        if normalized.net_npa_pct > normalized.gross_npa_pct:
            issues.append(
                f"net_npa_pct ({normalized.net_npa_pct}%) exceeds gross_npa_pct ({normalized.gross_npa_pct}%)."
            )

    if (
        normalized.profit_before_tax is not None
        and normalized.net_profit is not None
        and normalized.profit_before_tax > 0
        and normalized.net_profit > normalized.profit_before_tax * 1.15
    ):
        issues.append(
            f"net_profit ({normalized.net_profit}) exceeds profit_before_tax ({normalized.profit_before_tax}) by >15%; verify tax credits."
        )

    if (
        not is_banking_entity
        and normalized.total_assets is not None
        and normalized.total_equity is not None
        and normalized.current_liabilities is not None
        and normalized.non_current_liabilities is not None
        and normalized.total_assets > 0
    ):
        rhs = (
            normalized.total_equity
            + normalized.current_liabilities
            + normalized.non_current_liabilities
        )
        rel_diff = abs(normalized.total_assets - rhs) / normalized.total_assets
        if rel_diff > 0.03:
            issues.append(
                f"Balance sheet equation discrepancy: total_assets={normalized.total_assets} vs equity+liabilities={round(rhs, 2)} ({rel_diff*100:.1f}% diff)."
            )

    # 4. Duplicate / conflicting report check against existing verified row
    conflict_detected = False
    if existing_verified is not None and existing_verified.validation_status == "verified":
        conflicts = detect_conflicting_fields(normalized, existing_verified)
        if conflicts:
            conflict_detected = True
            issues.append(
                "Conflicts with existing verified record: " + ", ".join(conflicts)
            )

    final_status: ValidationStatus = "needs_review" if issues else "verified"
    final_rec = normalized.model_copy(
        update={
            "validation_status": final_status,
            "validation_notes": "; ".join(issues) if issues else normalized.validation_notes,
        }
    )
    return ValidationOutcome(
        record=final_rec,
        status=final_status,
        issues=issues,
        conflict_with_existing=conflict_detected,
    )
