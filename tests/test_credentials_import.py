"""Credential contracts can be imported independently of application imports."""

import subprocess
import sys

import pytest

from youtube_intelligence_mcp.credentials.contracts import (
    AmbiguousWriteFailure,
    AuthorizedFailureKind,
    AuthorizedRequestFailure,
)


def test_credentials_imports_first_in_fresh_process() -> None:
    subprocess.run(
        [sys.executable, "-c", "import youtube_intelligence_mcp.credentials"],
        check=True,
        timeout=10,
    )


def test_authorized_failure_classification_is_safe_and_typed() -> None:
    for kind in AuthorizedFailureKind:
        error = AuthorizedRequestFailure(kind)
        assert error.kind is kind
        assert str(error) == kind.value
    assert AmbiguousWriteFailure().kind is AuthorizedFailureKind.AMBIGUOUS_WRITE
    with pytest.raises(TypeError):
        AuthorizedRequestFailure("synthetic-secret")
