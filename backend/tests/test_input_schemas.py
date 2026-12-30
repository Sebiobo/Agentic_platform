import pytest
from pydantic import ValidationError

from schemas.build import BuildEditCreate
from schemas.conversation import MessageCreate
from schemas.project import ProjectCreate


@pytest.mark.parametrize(
    ("schema", "field"),
    [
        (MessageCreate, "content"),
        (ProjectCreate, "initial_prompt"),
        (BuildEditCreate, "instruction"),
    ],
)
def test_nul_is_rejected_and_multiline_text_is_kept(schema: type, field: str) -> None:
    text = "first line\nsecond line ăîș"
    assert getattr(schema(**{field: text}), field) == text
    with pytest.raises(ValidationError):
        schema(**{field: "a\x00b"})
