from app.core.logging import redact


def test_redacts_database_password() -> None:
    out = redact("postgresql+psycopg://surveyhub:s3cret@db:5432/surveyhub")
    assert "s3cret" not in out
    assert out == "postgresql+psycopg://surveyhub:***@db:5432/surveyhub"


def test_redacts_key_value_secrets() -> None:
    assert redact("api_key=abc123") == "api_key=***"
    assert "abc123" not in redact("token: abc123")


def test_redacts_anthropic_key() -> None:
    out = redact("key sk-ant-abcdEFGHIJKLMNOP")
    assert "EFGHIJKLMNOP" not in out
