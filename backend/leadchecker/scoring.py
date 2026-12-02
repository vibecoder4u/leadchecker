"""Explainable lead scoring; scoring never implies consent or purchase intent."""
from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class ScoreResult:
    score: int
    band: str
    reasons: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["reasons"] = list(self.reasons)
        return result


def score_lead(lead: dict[str, Any]) -> ScoreResult:
    """Score completeness and explicit buying signals, not sensitive traits."""
    score = 0
    reasons: list[str] = []
    if lead.get("email") or lead.get("phone"):
        score += 15
        reasons.append("Has a contact channel")
    if lead.get("need") or lead.get("requirement") or lead.get("service"):
        score += 20
        reasons.append("Stated a product or service need")
    if str(lead.get("source", "")).lower() == "referral":
        score += 15
        reasons.append("Came through a referral")
    preferences = ("preferred_time", "preferred_date", "preferred_slot", "preferred_branch",
                   "budget_range", "preferred_area", "course", "product", "quantity")
    if any(lead.get(key) not in (None, "") for key in preferences):
        score += 10
        reasons.append("Provided a useful preference")
    if lead.get("consent_status") == "granted":
        score += 20
        reasons.append("Contact permission recorded")
    score = min(score, 100)
    band = "high" if score >= 70 else "medium" if score >= 40 else "low"
    return ScoreResult(score=score, band=band, reasons=tuple(reasons))
