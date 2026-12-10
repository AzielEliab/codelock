"""Gate tethering: exact phrase, Closed vs Open."""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from codelock.gate import (
    ACK_PHRASE,
    AcknowledgmentError,
    Gate,
    GateClosedError,
    IdentityError,
)
from codelock.session import CodeLockSession


def test_gate_starts_closed() -> None:
    g = Gate()
    assert g.gate_open is False
    assert g.is_open is False
    with pytest.raises(GateClosedError):
        g.require_open()


def test_open_gate_wrong_phrase_fails() -> None:
    session = CodeLockSession("x = 1")
    with pytest.raises((AcknowledgmentError, ValueError)):
        session.open_gate("I agree")
    assert session.gate_open is False
    with pytest.raises((AcknowledgmentError, ValueError)):
        session.open_gate(ACK_PHRASE + " please")
    assert session.gate_open is False


def test_open_gate_exact_phrase_opens() -> None:
    session = CodeLockSession("x = 1")
    session.open_gate(ACK_PHRASE)
    assert session.gate_open is True
    assert session.gate.gate_open is True


def test_open_gate_strips_surrounding_whitespace() -> None:
    g = Gate()
    g.open(f"  {ACK_PHRASE}  ")
    assert g.gate_open is True


def test_cannot_assign_gate_open_to_skip_ack() -> None:
    g = Gate()
    with pytest.raises(AttributeError):
        g.gate_open = True  # type: ignore[misc]
    assert g.gate_open is False


def test_phrase_alone_cannot_authorize_privileged_action() -> None:
    """SEC-051: the public phrase is consent, not an authenticated identity."""
    gate = Gate()
    gate.open(ACK_PHRASE)
    assert gate.gate_open is True
    assert gate.consent_recorded is True
    assert gate.authorized is False
    with pytest.raises(IdentityError):
        gate.authorize(ACK_PHRASE)
    with pytest.raises(IdentityError):
        gate.authorize()
    with pytest.raises(IdentityError):
        gate.require_authorized()
    assert gate.authorized is False


def test_consent_phrase_never_reaches_identity_check() -> None:
    seen: list[str] = []

    def accept_any(credential: str) -> bool:
        seen.append(credential)
        return True

    gate = Gate(identity_check=accept_any)
    gate.open(f"  {ACK_PHRASE}  ")
    with pytest.raises(IdentityError):
        gate.authorize(ACK_PHRASE)
    with pytest.raises(IdentityError):
        gate.authorize(f"\n{ACK_PHRASE}\n")
    with pytest.raises(IdentityError):
        gate.authorize(ACK_PHRASE.encode("utf-8"))
    assert seen == []
    assert gate.authorized is False
    assert gate.gate_open is True


def test_identity_check_must_return_true() -> None:
    gate = Gate(identity_check=lambda _credential: "yes")  # type: ignore[arg-type, return-value]
    with pytest.raises(IdentityError):
        gate.authorize("verified-caller")
    assert gate.authorized is False


def test_unconfigured_identity_check_fails_closed() -> None:
    gate = Gate()
    with pytest.raises(IdentityError):
        gate.authorize("not-the-consent-phrase")
    assert gate.authorized is False
    assert gate.gate_open is False


def test_separate_identity_check_authorizes_without_opening_gate() -> None:
    expected = "verified-caller"

    def verify(credential: str) -> bool:
        return credential == expected

    gate = Gate(identity_check=verify)
    with pytest.raises(IdentityError):
        gate.authorize("someone-else")
    assert gate.authorized is False
    gate.authorize(expected)
    assert gate.authorized is True
    assert gate.gate_open is False
    assert gate.consent_recorded is False
    gate.require_authorized()
    with pytest.raises(GateClosedError):
        gate.require_open()


def test_close_drops_consent_and_authorization() -> None:
    gate = Gate(identity_check=lambda credential: credential == "verified-caller")
    gate.open(ACK_PHRASE)
    gate.authorize("verified-caller")
    assert gate.gate_open is True
    assert gate.authorized is True
    gate.close()
    assert gate.gate_open is False
    assert gate.authorized is False
    with pytest.raises(IdentityError):
        gate.require_authorized()


def test_authorized_cannot_be_assigned() -> None:
    gate = Gate()
    with pytest.raises(AttributeError):
        gate.authorized = True  # type: ignore[misc]
    assert gate.authorized is False


def test_identity_check_must_be_callable() -> None:
    with pytest.raises(TypeError):
        Gate(identity_check="not-callable")  # type: ignore[arg-type]


def test_gate_wording_does_not_treat_phrase_as_a_key() -> None:
    source = Path(inspect.getfile(Gate)).read_text(encoding="utf-8")
    lowered = source.lower()
    assert "only key" not in lowered
    assert "not an authenticated identity" in lowered
    assert "consent" in lowered
