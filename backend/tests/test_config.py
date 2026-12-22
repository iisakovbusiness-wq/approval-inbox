import pytest
from pydantic import ValidationError

from app.config import Settings


def test_a_missing_setting_does_not_print_the_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("INBOX_DATABASE_URL", raising=False)
    monkeypatch.setenv("INBOX_SESSION_SECRET", "hush-" * 8)
    with pytest.raises(ValidationError, match="database_url") as error:
        Settings()
    assert "hush" not in str(error.value)
