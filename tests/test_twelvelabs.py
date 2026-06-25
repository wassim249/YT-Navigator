"""Tests for the optional TwelveLabs integration.

The no-network tests run everywhere and assert the integration stays disabled
(and never touches the SDK) unless ``TWELVELABS_API_KEY`` is set. The live test
is skipped automatically when the key is absent.
"""

import os

import pytest
from django.test import override_settings

from app.services.twelvelabs import (
    TwelveLabsNotConfiguredError,
    TwelveLabsService,
)


@override_settings(TWELVELABS_API_KEY=None)
def test_disabled_without_key():
    """Without an API key the integration reports itself as disabled."""
    assert TwelveLabsService.is_enabled() is False


@override_settings(TWELVELABS_API_KEY=None)
def test_client_raises_when_not_configured():
    """Accessing the client without a key fails loudly instead of calling the SDK."""
    service = TwelveLabsService()
    with pytest.raises(TwelveLabsNotConfiguredError):
        _ = service.client


@override_settings(TWELVELABS_API_KEY="dummy-key")
def test_enabled_with_key():
    """A configured key flips the integration on."""
    assert TwelveLabsService.is_enabled() is True


@pytest.mark.skipif(
    not os.getenv("TWELVELABS_API_KEY"),
    reason="TWELVELABS_API_KEY not set; skipping live TwelveLabs call",
)
def test_marengo_text_embedding_is_512_dim():
    """Marengo returns a 512-dimensional text embedding (live smoke test)."""
    from twelvelabs import TwelveLabs

    client = TwelveLabs(api_key=os.environ["TWELVELABS_API_KEY"])
    response = client.embed.create(model_name="marengo3.0", text="a person riding a bicycle")
    vector = response.text_embedding.segments[0].float_
    assert len(vector) == 512
