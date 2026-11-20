# Copyright 2026 Gold Diamond Studios / PLE Titan Team
"""PLE-Titan Dual-Mode Evaluator & Auto-Judge for Independent Pre-Submission Audit."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class EvaluationMode(str, Enum):
    WEIGHTED_RUBRIC = "weighted_rubric"
    PLE_OBJECTIVE = "ple_objective"


@dataclass
class CriterionResult:
    name: str
    weight: float
    score: float  # 0.0 to 1.0
    is_hard_constraint: bool
    passed: bool
    evidence: str = ""


@dataclass
class AuditReport:
    mode: EvaluationMode
    estimated_score: float
    hard_constraints_met: bool
    all_deliverables_intact: bool
    passed_gate: bool
    criteria: list[CriterionResult] = field(default_factory=list)
    deliverable_hashes: dict[str, str] = field(default_factory=dict)
    summary: str = ""


class TitanEvaluator:
    """Evaluates task deliverables using weighted rubrics or the official PLE equation:

        s = 0.4 * p + 0.6 * G * O'
    """

    SCORE_THRESHOLD = 0.95

    @classmethod
    def compute_file_hash(cls, content: bytes | str) -> str:
        if isinstance(content, str):
            content = content.encode("utf-8")
        return hashlib.sha256(content).hexdigest()

    @classmethod
    def evaluate_ple_objective(
        cls,
        soft_constraints_passed: int,
        total_soft_constraints: int,
        hard_constraints_passed: bool,
        objective_value: float,
        naive_baseline: float = 0.0,
        certified_optimum: float = 1.0,
    ) -> float:
        """Calculates official PLE score: s = 0.4*p + 0.6*G*O'."""
        # p: fraction of soft constraints met
        p = (
            float(soft_constraints_passed) / float(total_soft_constraints)
            if total_soft_constraints > 0
            else 1.0
        )
        p = min(1.0, max(0.0, p))

        # G: 1 if all hard constraints met, 0 if any violated
        g = 1.0 if hard_constraints_passed else 0.0

        # O': normalized objective score
        denom = certified_optimum - naive_baseline
        if denom == 0.0:
            o_prime = 1.0 if objective_value >= certified_optimum else 0.0
        else:
            o_prime = (objective_value - naive_baseline) / denom
        o_prime = min(1.0, max(0.0, o_prime))

        # Formula
        score = (0.4 * p) + (0.6 * g * o_prime)
        return round(score, 4)

    @classmethod
    def evaluate_weighted_rubric(cls, criteria: list[CriterionResult]) -> tuple[float, bool]:
        """Calculates weighted rubric score and checks for hard constraint violations."""
        if not criteria:
            return 0.0, False

        total_weight = sum(c.weight for c in criteria)
        weighted_sum = sum(c.weight * min(1.0, max(0.0, c.score)) for c in criteria)
        score = (weighted_sum / total_weight) if total_weight > 0 else 0.0

        # If ANY hard constraint failed, hard_constraints_met = False
        hard_constraints_met = all(c.passed for c in criteria if c.is_hard_constraint)

        return round(score, 4), hard_constraints_met

    @classmethod
    def parse_verifier_output(cls, text: str) -> dict[str, Any]:
        """Extracts structured audit evidence and criteria from Verifier output."""
        criteria = []
        is_ple_formula = "PLE_OBJECTIVE" in text or "HARD_CONSTRAINTS" in text

        # Look for JSON block in markdown
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                return data
            except Exception:
                pass

        # Fallback text parsing
        passed_status = "STATUS: PASS" in text.upper()
        estimated = 0.95 if passed_status else 0.50

        return {
            "mode": "ple_objective" if is_ple_formula else "weighted_rubric",
            "passed": passed_status,
            "estimated_score": estimated,
            "hard_constraints_met": passed_status,
            "evidence": text[:500],
        }
