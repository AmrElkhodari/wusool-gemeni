import pytest
from pydantic import ValidationError

from ai_core.schemas.common import StudentContext


def test_only_grade_four_or_five_allowed():
    with pytest.raises(ValidationError):
        StudentContext(grade=3, language="ar")
