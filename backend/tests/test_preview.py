import uuid

import pytest

from api.routes.preview import to_preview_read
from config import settings
from services.preview import PreviewState


def test_preview_url_uses_the_public_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        settings, "PREVIEW_PUBLIC_URL", "https://{port}.preview.example.com"
    )
    running = PreviewState("running", "http://127.0.0.1:32768", "c", "i")
    stopped = PreviewState("stopped", None, "c", "i")

    url = to_preview_read(uuid.uuid4(), running).url
    assert url == "https://32768.preview.example.com"
    assert to_preview_read(uuid.uuid4(), stopped).url is None
