import pytest
from pydantic import ValidationError

from schemas.project import ProjectPlan

PLAN = {
    "summary": "s",
    "target_users": "u",
    "features": [{"name": "f", "description": "d", "priority": "must_have"}],
    "pages": [{"name": "p", "purpose": "x", "features": ["f"]}],
    "design_direction": "d",
    "acceptance_criteria": ["works"],
}


@pytest.mark.parametrize(
    "field", ["assumptions", "open_questions", "acceptance_criteria"]
)
def test_plan_items_are_bounded(field: str) -> None:
    ProjectPlan.model_validate(PLAN | {field: ["x" * 500]})
    with pytest.raises(ValidationError):
        ProjectPlan.model_validate(PLAN | {field: ["x" * 501]})
