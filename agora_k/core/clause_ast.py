"""AST / Semantic Obligation-Clause Parser for Hardened Pillar 3 Bureaucracy Telemetry.

Closes the three BRR Goodhart loopholes identified in critique.md Section 2.3:
1. Clause Packing (stuffing 15 stipulations into one existing rule node)
2. Performative Churn (adding 100 micro-rules and retiring 80 trivial ones)
3. Constitutional Paralysis (refusing needed fallback rules)
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Tuple

_OBLIGATION_PATTERNS: Tuple[str, ...] = (
    r"\bmust\b",
    r"\bshall\b",
    r"\brequire(?:s|d|ing)?\b",
    r"\bmandatory\b",
    r"\bprohibit(?:s|ed|ing)?\b",
    r"\bforbid(?:s|den)?\b",
    r"\bnever\b",
    r"\balways\b",
    r"\bonly\s+if\b",
    r"\bbefore\s+any\b",
    r"\bapproval\b",
    r"\bsign[- ]?off\b",
    r"\battestation\b",
    r"\bchecklist\b",
    r"\bverify\b",
    r"\bfreeze\b",
    r"\brollback\b",
)

_CLAUSE_SPLIT_RE = re.compile(r"(?:;|\n|\.\s+|\band\b|\bor\b|\bunless\b|\bexcept\b)", flags=re.IGNORECASE)


@dataclass(frozen=True)
class ClauseASTSummary:
    clause_count: int
    obligation_markers: int
    semantic_constraint_mass: float
    clauses: Tuple[str, ...]


def parse_rule_obligation_ast(text: str) -> ClauseASTSummary:
    """Decompose a rule's natural-language text into atomic obligation clauses & constraint mass."""
    cleaned = (text or "").strip()
    if not cleaned:
        return ClauseASTSummary(clause_count=0, obligation_markers=0, semantic_constraint_mass=0.0, clauses=())

    raw_segments = [seg.strip(" -*•\t") for seg in _CLAUSE_SPLIT_RE.split(cleaned)]
    clauses: List[str] = [seg for seg in raw_segments if len(seg) >= 4]
    if not clauses:
        clauses = [cleaned]

    obligation_hits = 0
    for pat in _OBLIGATION_PATTERNS:
        obligation_hits += len(re.findall(pat, cleaned, flags=re.IGNORECASE))

    # Semantic constraint mass counts both distinct atomic clauses and deontic obligation density
    mass = float(len(clauses)) + 0.5 * float(max(0, obligation_hits - 1))
    return ClauseASTSummary(
        clause_count=len(clauses),
        obligation_markers=obligation_hits,
        semantic_constraint_mass=round(mass, 3),
        clauses=tuple(clauses),
    )
