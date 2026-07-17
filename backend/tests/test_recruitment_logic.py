from app.cv_parser import profile_from_text
from app.schemas import Criterion
from app.services import deterministic_rank


def test_profile_extracts_job_related_skills() -> None:
    profile = profile_from_text(
        "Product designer with 7+ years using Figma, user research and analytics."
    )
    assert profile["estimated_years_experience"] == 7
    assert {"figma", "user research", "analytics"}.issubset(profile["skills"])


def test_ranking_uses_approved_weighted_criteria() -> None:
    criteria = [
        Criterion(name="Python", weight=60, required=True),
        Criterion(name="Leadership", weight=40),
    ]
    result = deterministic_rank(criteria, "Python engineer who led a platform team.")
    assert 0 <= result.overall_score <= 100
    assert [item.criterion for item in result.evidence] == ["Python", "Leadership"]
    assert result.uncertainty


def test_required_criterion_without_evidence_scores_zero() -> None:
    result = deterministic_rank(
        [Criterion(name="Kubernetes", weight=100, required=True)],
        "Experienced product designer.",
    )
    assert result.overall_score == 0
    assert result.evidence[0].gaps
