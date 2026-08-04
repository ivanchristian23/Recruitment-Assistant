from app.cv_parser import profile_from_text
from app.ranking import redact_cv_for_ranking
from app.schemas import CandidateAssessmentSet, CandidateEvidence, Criterion, RankingCriteriaProposal
from app.services import calculate_ranking, default_ranking_criteria, deterministic_rank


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
    assert result.required_gaps == ["Kubernetes"]


def test_server_calculates_weighted_score_from_grounded_evidence() -> None:
    criteria = [
        Criterion(criterion_id="python", name="Python", weight=60, required=True),
        Criterion(criterion_id="leadership", name="Leadership", weight=40),
    ]
    cv = "Built Python services for five years. Led a platform team across three regions."
    assessments = CandidateAssessmentSet(
        assessments=[
            CandidateEvidence(
                criterion_id="python",
                criterion="Python",
                score=90,
                evidence=["Built Python services for five years."],
                confidence="high",
            ),
            CandidateEvidence(
                criterion_id="leadership",
                criterion="Leadership",
                score=50,
                evidence=["Led a platform team across three regions."],
                confidence="medium",
            ),
        ]
    )
    result = calculate_ranking(criteria, assessments, cv)
    assert result.overall_score == 74
    assert result.required_gaps == []
    assert result.confidence == "medium"


def test_unverifiable_ai_quote_cannot_create_a_high_score() -> None:
    criteria = [Criterion(criterion_id="k8s", name="Kubernetes", weight=100, required=True)]
    assessments = CandidateAssessmentSet(
        assessments=[
            CandidateEvidence(
                criterion_id="k8s",
                criterion="Kubernetes",
                score=100,
                evidence=["Managed Kubernetes at global scale."],
                confidence="high",
            )
        ]
    )
    result = calculate_ranking(criteria, assessments, "Experienced product designer.")
    assert result.overall_score <= 40
    assert result.required_gaps == ["Kubernetes"]
    assert any("Unverified quotation" in item for item in result.uncertainty)


def test_ranking_input_redacts_contact_and_protected_fields() -> None:
    redacted = redact_cv_for_ranking(
        "Maya Chen\nmaya@example.com\n+966 55 123 4567\nNationality: Canadian\nPython",
        "Maya Chen",
    )
    assert "Maya Chen" not in redacted
    assert "maya@example.com" not in redacted
    assert "+966 55 123 4567" not in redacted
    assert "Canadian" not in redacted
    assert "Python" in redacted


def test_title_aware_criteria_are_valid_and_editable() -> None:
    criteria = default_ranking_criteria("Senior Software Engineer")
    proposal = RankingCriteriaProposal(criteria=criteria)
    assert sum(item.weight for item in proposal.criteria) == 100
    assert 4 <= len(proposal.criteria) <= 8
    assert any("technical" in item.name.casefold() for item in proposal.criteria)
    assert all(item.criterion_id == "" for item in proposal.criteria)


def test_different_job_families_receive_different_criteria() -> None:
    engineering = {item.name for item in default_ranking_criteria("Software Engineer")}
    recruiting = {item.name for item in default_ranking_criteria("Recruitment Specialist")}
    assert engineering != recruiting


def test_fallback_uses_job_description_to_identify_job_family() -> None:
    criteria = default_ranking_criteria(
        "Specialist",
        "Build and maintain software services using Python, APIs, testing, and code review.",
    )
    assert any("technical" in item.name.casefold() for item in criteria)
