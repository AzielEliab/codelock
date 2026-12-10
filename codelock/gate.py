"""Gate tethering for CodeLock Mode.

Cognitive-altering modes require explicit consent, the public phrase:

    This tool alters perception, not meaning.

That phrase records consent. It is not an authenticated identity and
it does not authorize a privileged action. Privileged authorization
uses ``authorize`` and a separate identity check.

Normalize mode is always available, whether the gate is Open or Closed.
"""

from __future__ import annotations

from collections.abc import Callable

ACK_PHRASE = "This tool alters perception, not meaning."

IdentityCheck = Callable[[str], bool]


class GateClosedError(RuntimeError):
    """Raised when CodeLock Mode is requested while the gate is Closed."""

    def __init__(self, message: str | None = None) -> None:
        super().__init__(
            message
            or (
                "CodeLock Mode is disabled while the gate is Closed. "
                "Normalize remains available. Open the gate by acknowledging: "
                f"{ACK_PHRASE!r}"
            )
        )


class AcknowledgmentError(ValueError):
    """Raised when open() is given a phrase other than the consent phrase."""

    def __init__(self, got: str) -> None:
        super().__init__(
            "Opening the gate requires acknowledging the exact phrase: "
            f"{ACK_PHRASE!r} (got {got!r})"
        )


class IdentityError(PermissionError):
    """Raised when a privileged action lacks a verified identity.

    The public acknowledgment phrase is consent. It is not accepted here.
    """

    def __init__(self, message: str | None = None) -> None:
        super().__init__(
            message
            or (
                "Privileged action refused. The acknowledgment phrase is consent, "
                "not an authenticated identity."
            )
        )


def _credential_text(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", errors="replace")
    return str(value)


def _is_consent_phrase(value: object) -> bool:
    return _credential_text(value).strip() == ACK_PHRASE


def check_identity(
    credential: object,
    identity_check: IdentityCheck | None = None,
) -> None:
    """Authenticate ``credential`` with a separate identity check.

    The public acknowledgment phrase is refused and is not passed to
    ``identity_check``. It is consent, not an authenticated identity.
    When ``identity_check`` is missing, the check fails closed: no public
    string is treated as identity.

    ``identity_check`` must return ``True`` for an accepted credential.
    Other return values are a refusal. This library does not ship a
    shared secret or a public name as a credential.
    """
    if credential is None or _is_consent_phrase(credential):
        raise IdentityError(
            "The public acknowledgment phrase is consent, not an authenticated identity. "
            "It cannot authorize a privileged action."
        )
    text = _credential_text(credential).strip()
    if text == "":
        raise IdentityError(
            "Privileged action refused: no authenticated identity was presented."
        )
    if identity_check is None:
        raise IdentityError(
            "Privileged action refused: no identity check is configured. "
            "The acknowledgment phrase cannot authorize it."
        )
    try:
        accepted = identity_check(text)
    except IdentityError:
        raise
    except Exception as exc:
        raise IdentityError("Identity check failed.") from exc
    if accepted is not True:
        raise IdentityError(
            "Identity check did not authenticate this caller. "
            "The acknowledgment phrase cannot authorize a privileged action."
        )


class Gate:
    """Visible, enforceable gate. Closed by default.

    ``open(acknowledgment)`` records consent for CodeLock Mode when
    ``acknowledgment`` is the exact public phrase. Consent is not
    authentication. ``gate_open`` means that consent is recorded; it
    cannot be flipped to True by assignment.

    ``authorize(credential)`` is the identity check for a privileged
    action. The consent phrase is refused there. With no identity check
    configured, authorization fails closed.
    """

    def __init__(
        self,
        *,
        open: bool = False,
        identity_check: IdentityCheck | None = None,
    ) -> None:
        # Refused: skipping consent is not allowed. The phrase records
        # consent; it does not authenticate the caller.
        if open:
            raise AcknowledgmentError(
                "Gate(open=True) is not allowed; call Gate.open(ACK_PHRASE)"
            )
        if identity_check is not None and not callable(identity_check):
            raise TypeError("identity_check must be callable")
        self._open = False
        self._authorized = False
        self._identity_check = identity_check

    @property
    def gate_open(self) -> bool:
        """Consent for CodeLock Mode. Not an authenticated identity."""
        return self._open

    @property
    def is_open(self) -> bool:
        return self._open

    @property
    def consent_recorded(self) -> bool:
        """True after the public acknowledgment phrase is accepted."""
        return self._open

    @property
    def authorized(self) -> bool:
        """True only after a separate identity check. Never set by the phrase."""
        return self._authorized

    def open(self, acknowledgment: str) -> None:
        """Record consent for CodeLock Mode. Does not authenticate or authorize.

        ``acknowledgment`` must match ACK_PHRASE exactly (leading and
        trailing whitespace is ignored).
        """
        got = acknowledgment if isinstance(acknowledgment, str) else str(acknowledgment)
        if got.strip() != ACK_PHRASE:
            raise AcknowledgmentError(got)
        self._open = True

    def close(self) -> None:
        """Drop consent and any authorization from the separate identity check."""
        self._open = False
        self._authorized = False

    def authorize(self, credential: object = None) -> None:
        """Authorize a privileged action after a separate identity check.

        Consent recorded by ``open`` is not consulted and is not sufficient.
        The public acknowledgment phrase is refused.
        """
        check_identity(credential, self._identity_check)
        self._authorized = True

    def require_open(self) -> None:
        """Require consent for CodeLock Mode. Does not check identity."""
        if not self._open:
            raise GateClosedError()

    def require_authorized(self) -> None:
        """Require a verified identity. The consent phrase is not enough."""
        if not self._authorized:
            raise IdentityError()

    def __repr__(self) -> str:
        state = "Open" if self._open else "Closed"
        return f"Gate({state})"
