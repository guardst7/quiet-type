import hashlib
import io
import json
import threading

import pytest

from quiettype.models import Cancelled, ModelStore, download_file


class Response(io.BytesIO):
    url = "https://example.invalid/model"


def test_download_rejects_wrong_hash(tmp_path, monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: Response(b"corrupt"))
    spec = {
        "name": "model.bin",
        "url": "https://example.invalid/model",
        "size": 7,
        "sha256": "0" * 64,
    }
    with pytest.raises(ValueError, match="verification"):
        download_file(spec, tmp_path, threading.Event(), lambda n: None)


def test_download_cancellation_is_cooperative(tmp_path, monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: Response(b"data"))
    stop = threading.Event()
    stop.set()
    with pytest.raises(Cancelled):
        download_file(
            {"name": "model.bin", "url": "https://example.invalid/model", "size": 4},
            tmp_path,
            stop,
            lambda n: None,
        )


def test_failed_replacement_preserves_installed_model(tmp_path, monkeypatch):
    folder = tmp_path / "base.en"
    folder.mkdir()
    (folder / "original").write_text("working copy")
    monkeypatch.setattr(
        "quiettype.models.download_file", lambda *a: (_ for _ in ()).throw(OSError("network error"))
    )
    with pytest.raises(OSError):
        ModelStore(tmp_path).install("base.en", threading.Event(), lambda *a: None)
    assert (folder / "original").read_text() == "working copy"
    assert [p.name for p in tmp_path.iterdir()] == ["base.en"]


def test_model_path_cannot_escape_store(tmp_path):
    with pytest.raises(ValueError):
        ModelStore(tmp_path).path("../../outside")


def test_speaker_readiness_and_corruption(tmp_path):
    store = ModelStore(tmp_path)
    folder = store.path("speakers")
    folder.mkdir()
    spec = {}
    for name in ["segmentation.onnx", "embedding.onnx"]:
        (folder / name).write_bytes(b"test")
        spec[name] = {"size": 4, "sha256": hashlib.sha256(b"test").hexdigest()}
    (folder / ".verified.json").write_text(json.dumps(spec))
    assert store.ready("speakers")
    store.verify("speakers")
    (folder / "embedding.onnx").write_bytes(b"oops")
    with pytest.raises(ValueError, match="damaged"):
        store.verify("speakers")
