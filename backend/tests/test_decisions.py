"""Offline tests for Feature 9's System 1 decisions and the combiner (no LLM, no AWS)."""
import uuid

import pytest

from app.ai.classifier import Classification
from app.ai.decisions import (
    Decomposition,
    Outcome,
    RuleResult,
    combine,
    evaluate_rule,
    run_decisions,
    Fact,
    Rule,
)
from app.ai.question_types import QuestionType
from app.services.retrieval_service import RetrievedChunk


def rule(field, op, value, vtype="number", rid="r", source=1):
    return Rule(id=rid, description=f"{field} {op} {value}", field=field, operator=op, value=value, value_type=vtype, source=source)


def facts(**kw):
    out = {}
    for k, v in kw.items():
        vtype = "boolean" if isinstance(v, bool) else "number" if isinstance(v, (int, float)) else "string"
        out[k] = Fact(field=k, value=v, value_type=vtype)
    return out


@pytest.mark.parametrize(
    "r, f, expected",
    [
        (rule("gpa", "gte", 3.5), facts(gpa=3.7), RuleResult.MET),
        (rule("gpa", "gte", 3.5), facts(gpa=3.2), RuleResult.NOT_MET),
        (rule("gpa", "gte", "3.5"), facts(gpa="3.50"), RuleResult.MET),  # strings coerced to numbers
        (rule("year_of_study", "gte", 2), facts(), RuleResult.UNKNOWN),  # missing fact → unknown, not a guess
        (rule("has_other_scholarship", "eq", False, "boolean"), facts(has_other_scholarship=True), RuleResult.NOT_MET),
        (rule("has_other_scholarship", "eq", False, "boolean"), facts(has_other_scholarship="no"), RuleResult.MET),
        (rule("enrollment", "in", ["full-time"], "string"), facts(enrollment="Full-Time"), RuleResult.MET),
        (rule("gpa", "gte", 3.5), facts(gpa="excellent"), RuleResult.UNKNOWN),  # uncomparable → unknown
    ],
)
def test_boolean_evaluator(r, f, expected):
    assert evaluate_rule(r, f) == expected


def test_combiner_all_and_any():
    M, N, U = RuleResult.MET, RuleResult.NOT_MET, RuleResult.UNKNOWN
    assert combine("all", [M, M]) == Outcome.ELIGIBLE
    assert combine("all", [M, N, U]) == Outcome.NOT_ELIGIBLE  # one failed rule is decisive
    assert combine("all", [M, U]) == Outcome.MISSING_INFO
    assert combine("any", [N, M]) == Outcome.ELIGIBLE
    assert combine("any", [N, U]) == Outcome.MISSING_INFO
    assert combine("any", [N, N]) == Outcome.NOT_ELIGIBLE
    assert combine("all", []) == Outcome.HUMAN_REVIEW  # nothing to decide → a human looks at it


def chunk(name="Scholarship_Rules.pdf", page=2, sim=0.3):
    return RetrievedChunk(uuid.uuid4(), uuid.uuid4(), name, page, "text", 0.03, sim, "both")


def test_scholarship_question_end_to_end_without_llm():
    # What the LLM decomposition would produce for: "year 2, GPA 3.7, already have a sports scholarship"
    d = Decomposition(
        topic="merit scholarship eligibility",
        logic="all",
        rules=[
            rule("year_of_study", "gte", 2, rid="year"),
            rule("gpa", "gte", 3.5, rid="gpa"),
            rule("has_other_scholarship", "eq", False, "boolean", rid="no_other"),
        ],
        facts=list(facts(year_of_study=2, gpa=3.7, has_other_scholarship=True).values()),
    )
    report = run_decisions(d, [chunk()], Classification(QuestionType.DECISION, 0.8, {}))

    assert report.outcome == Outcome.NOT_ELIGIBLE
    assert report.rule_results == {"year": RuleResult.MET, "gpa": RuleResult.MET, "no_other": RuleResult.NOT_MET}
    types = [x.type for x in report.decisions]
    assert types.count("boolean") == 3 and "choice" in types and "score" in types and "classification" in types
    assert all(x.source == "Scholarship_Rules.pdf — Page 2" for x in report.decisions if x.type == "boolean")


def test_missing_fact_gives_missing_info():
    d = Decomposition(topic="t", logic="all", rules=[rule("gpa", "gte", 3.5), rule("year_of_study", "gte", 2, rid="y")],
                      facts=list(facts(gpa=3.9).values()))
    report = run_decisions(d, [chunk()], Classification(QuestionType.DECISION, 0.8, {}))
    assert report.outcome == Outcome.MISSING_INFO and report.missing_facts == ["year_of_study"]
