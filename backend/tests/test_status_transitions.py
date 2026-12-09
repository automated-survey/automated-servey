import pytest

from app.models import ALLOWED_TRANSITIONS, SurveyStatus, can_transition

S = SurveyStatus


def test_every_status_has_a_rule() -> None:
    assert set(ALLOWED_TRANSITIONS) == set(SurveyStatus)


@pytest.mark.parametrize(
    ("src", "dst"),
    [
        (S.DISCOVERED, S.AVAILABLE),
        (S.AVAILABLE, S.IN_PROGRESS),
        (S.IN_PROGRESS, S.AWAITING_USER_REVIEW),
        (S.AWAITING_USER_REVIEW, S.COMPLETED),
        (S.COMPLETED, S.REJECTED),
        (S.UNAVAILABLE, S.AVAILABLE),
    ],
)
def test_allowed(src: SurveyStatus, dst: SurveyStatus) -> None:
    assert can_transition(src, dst)


@pytest.mark.parametrize(
    ("src", "dst"),
    [
        (S.DISCOVERED, S.COMPLETED),  # cannot complete without starting
        (S.AVAILABLE, S.COMPLETED),
        (S.EXPIRED, S.AVAILABLE),  # terminal
        (S.REJECTED, S.COMPLETED),  # terminal
        (S.COMPLETED, S.IN_PROGRESS),
    ],
)
def test_blocked(src: SurveyStatus, dst: SurveyStatus) -> None:
    assert not can_transition(src, dst)


@pytest.mark.parametrize("s", [S.REJECTED, S.EXPIRED])
def test_terminal_states(s: SurveyStatus) -> None:
    assert ALLOWED_TRANSITIONS[s] == frozenset()
