"""Feature 9: decomposition → structured decisions (in parallel) → combination.

    Question ─► LLM decompose (strict JSON, validated) ─► System 1 decisions, in parallel:
                                                            • Boolean  — each rule met? (typed evaluator)
                                                            • Choice   — which policy applies? (retrieval scores)
                                                          ─► Score    — 0..1 support for the outcome
                                                          ─► Combiner — plain code: eligible / not_eligible /
                                                                        missing_info / human_review

The LLM only *reads* (extracts rules and facts) and later *writes* the explanation. Every
decision is made by deterministic code that can be tested and audited.
"""
import logging
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from app.ai import prompts
from app.ai.classifier import Classification
from app.core import llm
from app.services.retrieval_service import RetrievedChunk

logger = logging.getLogger(__name__)

DECISION_TIMEOUT_SECONDS = 5


# ── 1. Decomposition (LLM → validated structure) ─────────────────────────────

Operator = Literal["eq", "neq", "gt", "gte", "lt", "lte", "in", "not_in"]
ValueType = Literal["number", "boolean", "string"]


class Rule(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    description: str = Field(min_length=1, max_length=300)
    field: str = Field(min_length=1, max_length=60)
    operator: Operator
    value: Any
    value_type: ValueType
    source: int = Field(ge=1)

    @field_validator("field")
    @classmethod
    def snake(cls, v: str) -> str:
        return v.strip().lower().replace(" ", "_")


class Fact(BaseModel):
    field: str = Field(min_length=1, max_length=60)
    value: Any
    value_type: ValueType
    quote: str | None = Field(default=None, max_length=300)

    @field_validator("field")
    @classmethod
    def snake(cls, v: str) -> str:
        return v.strip().lower().replace(" ", "_")


class Decomposition(BaseModel):
    topic: str = Field(max_length=200)
    logic: Literal["all", "any"]
    rules: list[Rule] = Field(max_length=12)
    facts: list[Fact] = Field(max_length=20)


@dataclass
class DecompositionResult:
    decomposition: Decomposition | None
    error: str | None
    input_tokens: int = 0
    output_tokens: int = 0


def decompose(question: str, chunks: list[RetrievedChunk], history: list[dict] | None = None) -> DecompositionResult:
    """LLM extracts rules (with sources) and the user's facts. Validated with Pydantic."""
    result = llm.call_tool(
        system=prompts.DECOMPOSE_SYSTEM,
        user=f"{prompts.format_documents(chunks)}\n\n{prompts.wrap_question(question, history)}",
        tool_name=prompts.DECOMPOSE_TOOL["name"],
        tool_description=prompts.DECOMPOSE_TOOL["description"],
        schema=prompts.DECOMPOSE_TOOL["schema"],
        max_tokens=1500,
    )
    try:
        d = Decomposition.model_validate(result.data)
    except ValidationError as exc:
        logger.warning("Invalid decomposition: %s", exc.errors()[:3])
        return DecompositionResult(None, "invalid_decomposition", result.input_tokens, result.output_tokens)
    # Drop rules that cite a document we never provided (the model can't invent sources).
    valid_rules = [r for r in d.rules if r.source <= len(chunks)]
    if len(valid_rules) != len(d.rules):
        logger.warning("Dropped %d rules with unknown sources", len(d.rules) - len(valid_rules))
    d.rules = valid_rules
    return DecompositionResult(d, None, result.input_tokens, result.output_tokens)


# ── 2. System 1 decisions ────────────────────────────────────────────────────

class RuleResult(StrEnum):
    MET = "met"
    NOT_MET = "not_met"
    UNKNOWN = "unknown"  # the user didn't give the fact this rule needs


@dataclass
class Decision:
    type: str  # "boolean" | "choice" | "score" | "classification"
    name: str
    input: dict
    result: Any
    source: str | None = None
    detail: str | None = None


def _coerce(value: Any, value_type: str) -> Any:
    if isinstance(value, list):
        return [_coerce(v, value_type) for v in value]
    if value_type == "number":
        if isinstance(value, bool):
            return float(value)
        return float(str(value).replace(",", "").strip())
    if value_type == "boolean":
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in {"true", "yes", "y", "1"}:
            return True
        if text in {"false", "no", "n", "0", "none"}:
            return False
        raise ValueError(f"not a boolean: {value!r}")
    return str(value).strip().lower()


def evaluate_rule(rule: Rule, facts: dict[str, Fact]) -> RuleResult:
    """Boolean decision: deterministic, typed. Missing or uncomparable fact → UNKNOWN (never a guess)."""
    fact = facts.get(rule.field)
    if fact is None:
        return RuleResult.UNKNOWN
    try:
        actual = _coerce(fact.value, rule.value_type)
        expected = _coerce(rule.value, rule.value_type)
    except (ValueError, TypeError):
        return RuleResult.UNKNOWN

    op = rule.operator
    try:
        if op == "eq":
            ok = actual == expected
        elif op == "neq":
            ok = actual != expected
        elif op == "gt":
            ok = actual > expected
        elif op == "gte":
            ok = actual >= expected
        elif op == "lt":
            ok = actual < expected
        elif op == "lte":
            ok = actual <= expected
        elif op == "in":
            ok = actual in (expected if isinstance(expected, list) else [expected])
        else:  # not_in
            ok = actual not in (expected if isinstance(expected, list) else [expected])
    except TypeError:
        return RuleResult.UNKNOWN
    return RuleResult.MET if ok else RuleResult.NOT_MET


def choose_policy(chunks: list[RetrievedChunk], rules: list[Rule]) -> Decision:
    """Choice decision: which policy document governs this question?

    Votes = retrieval score of each document's chunks, plus a bonus for every rule sourced from it.
    """
    votes: dict[str, float] = defaultdict(float)
    for c in chunks:
        votes[c.filename] += c.score
    for r in rules:
        votes[chunks[r.source - 1].filename] += 0.02
    ranked = sorted(votes.items(), key=lambda kv: kv[1], reverse=True)
    total = sum(votes.values()) or 1.0
    best, best_votes = ranked[0]
    return Decision(
        type="choice",
        name="Which policy applies",
        input={"candidates": [name for name, _ in ranked]},
        result=best,
        detail=f"confidence {best_votes / total:.0%}",
    )


def support_score(rule_results: list[RuleResult], chunks: list[RetrievedChunk], rules: list[Rule]) -> Decision:
    """Score decision: 0..1 — how strongly the documents support a positive outcome.

    = (share of rules met, unknown counts half) × evidence strength (similarity of the rule sources).
    """
    if not rule_results:
        value = 0.0
    else:
        points = {RuleResult.MET: 1.0, RuleResult.UNKNOWN: 0.5, RuleResult.NOT_MET: 0.0}
        rule_share = sum(points[r] for r in rule_results) / len(rule_results)
        sims = [chunks[r.source - 1].similarity or 0.0 for r in rules]
        evidence = min(1.0, (sum(sims) / len(sims)) / 0.25) if sims else 0.0
        value = round(rule_share * (0.5 + 0.5 * evidence), 2)
    band = "strong" if value >= 0.75 else "moderate" if value >= 0.4 else "weak"
    return Decision(
        type="score",
        name="Support for a positive outcome",
        input={"rules": len(rule_results)},
        result=value,
        detail=band,
    )


# ── 3. Run decisions in parallel, then combine (plain code) ──────────────────

class Outcome(StrEnum):
    ELIGIBLE = "eligible"
    NOT_ELIGIBLE = "not_eligible"
    MISSING_INFO = "missing_info"
    HUMAN_REVIEW = "human_review"


@dataclass
class DecisionReport:
    topic: str
    logic: str
    outcome: Outcome
    decisions: list[Decision] = field(default_factory=list)
    rule_results: dict[str, RuleResult] = field(default_factory=dict)
    missing_facts: list[str] = field(default_factory=list)
    failed: bool = False

    def to_json(self) -> dict:
        return {
            "topic": self.topic,
            "logic": self.logic,
            "outcome": self.outcome,
            "missing_facts": self.missing_facts,
            "decisions": [asdict(d) for d in self.decisions],
        }


def combine(logic: str, results: list[RuleResult]) -> Outcome:
    """The combiner: plain AND/OR logic, no LLM."""
    if not results:
        return Outcome.HUMAN_REVIEW
    if logic == "all":
        if RuleResult.NOT_MET in results:
            return Outcome.NOT_ELIGIBLE
        if RuleResult.UNKNOWN in results:
            return Outcome.MISSING_INFO
        return Outcome.ELIGIBLE
    # any
    if RuleResult.MET in results:
        return Outcome.ELIGIBLE
    if RuleResult.UNKNOWN in results:
        return Outcome.MISSING_INFO
    return Outcome.NOT_ELIGIBLE


_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="decision")


def run_decisions(
    d: Decomposition, chunks: list[RetrievedChunk], classification: Classification
) -> DecisionReport:
    facts = {f.field: f for f in d.facts}
    decisions: list[Decision] = [
        Decision(
            type="classification",
            name="Question type",
            input={"model": "Titan embedding + logistic regression"},
            result=classification.question_type,
            detail=f"confidence {classification.confidence:.0%}",
        )
    ]
    if not d.rules:
        return DecisionReport(d.topic, d.logic, Outcome.HUMAN_REVIEW, decisions, failed=True)

    # Independent decisions run in parallel, each with a timeout.
    rule_futures = {r.id: _pool.submit(evaluate_rule, r, facts) for r in d.rules}
    choice_future = _pool.submit(choose_policy, chunks, d.rules)

    results: dict[str, RuleResult] = {}
    failed = False
    for rule in d.rules:
        try:
            results[rule.id] = rule_futures[rule.id].result(timeout=DECISION_TIMEOUT_SECONDS)
        except (FutureTimeout, Exception):
            logger.exception("Boolean decision %s failed", rule.id)
            failed = True
            results[rule.id] = RuleResult.UNKNOWN
        fact = facts.get(rule.field)
        decisions.append(
            Decision(
                type="boolean",
                name=rule.description,
                input={
                    "rule": f"{rule.field} {rule.operator} {rule.value}",
                    "user_value": fact.value if fact else None,
                },
                result=results[rule.id],
                source=chunks[rule.source - 1].reference,
            )
        )
    try:
        decisions.insert(1, choice_future.result(timeout=DECISION_TIMEOUT_SECONDS))
    except (FutureTimeout, Exception):
        logger.exception("Choice decision failed")
        failed = True

    ordered = [results[r.id] for r in d.rules]
    decisions.append(support_score(ordered, chunks, d.rules))

    outcome = Outcome.HUMAN_REVIEW if failed else combine(d.logic, ordered)
    missing = sorted({r.field for r in d.rules if results[r.id] == RuleResult.UNKNOWN})
    return DecisionReport(d.topic, d.logic, outcome, decisions, results, missing, failed)
