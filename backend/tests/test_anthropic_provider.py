from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import BaseModel

from app.ai.provider import AIError, AnthropicProvider


class Out(BaseModel):
    x: int


def _provider(
    response: Any = None, exc: Exception | None = None
) -> tuple[AnthropicProvider, list[dict[str, Any]]]:
    p = AnthropicProvider(api_key="test", model="claude-opus-5-5", timeout=5)
    calls: list[dict[str, Any]] = []

    def parse(**kw: Any) -> Any:
        calls.append(kw)
        if exc:
            raise exc
        return response

    p._client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(parse=parse)))  # type: ignore[assignment]
    return p, calls


def _resp(stop: str = "end_turn", parsed: Any = None) -> Any:
    return SimpleNamespace(
        stop_reason=stop,
        parsed_output=parsed,
        usage=SimpleNamespace(input_tokens=7, output_tokens=3),
    )


def test_success_and_request_shape() -> None:
    p, calls = _provider(_resp(parsed=Out(x=1)))
    r = p.structured(system="s", user="u", schema=Out, effort="low")
    assert r.output == Out(x=1) and r.input_tokens == 7
    kw = calls[0]
    assert kw["model"] == "claude-opus-5-5"
    assert kw["output_format"] is Out
    assert kw["output_config"] == {"effort": "low"}
    assert kw["fallbacks"] == "default"
    assert "thinking" not in kw and "temperature" not in kw


@pytest.mark.parametrize(
    ("stop", "parsed", "kind"),
    [
        ("refusal", None, "refusal"),
        ("max_tokens", None, "truncated"),
        ("end_turn", None, "invalid_output"),
    ],
)
def test_bad_responses(stop: str, parsed: Any, kind: str) -> None:
    p, _ = _provider(_resp(stop, parsed))
    with pytest.raises(AIError) as e:
        p.structured(system="s", user="u", schema=Out, effort="low")
    assert e.value.kind == kind
