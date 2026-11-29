"""Hostile or oversized media must be refused with a clear message, not crash the service or exhaust its memory."""
import io
import os
import tempfile

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app import common
from app.main import app

client = TestClient(app)


def _avi(n_frames, w=112, h=112):
    path = os.path.join(tempfile.mkdtemp(), "v.avi")
    vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 25, (w, h))
    rng = np.random.default_rng(0)
    for _ in range(n_frames):
        vw.write(rng.integers(0, 255, (h, w, 3), dtype=np.uint8))
    vw.release()
    with open(path, "rb") as f:
        return f.read()


def _predict(data, name="v.avi"):
    url = client.post("/uploads", files={"file": (name, io.BytesIO(data))}).json()["file_url"]
    return client.post("/ef-estimation/predict", json={"file_url": url})


def test_a_video_with_too_many_frames_is_refused(monkeypatch):
    monkeypatch.setattr(common, "MAX_VIDEO_FRAMES", 5)
    r = _predict(_avi(12))
    assert r.status_code == 422 and "frames" in r.json()["detail"]


def test_a_video_within_the_frame_limit_is_still_read(monkeypatch):
    monkeypatch.setattr(common, "MAX_VIDEO_FRAMES", 50)
    from app.ef_estimation import model as m

    monkeypatch.setattr(m, "_model_available", lambda: False)
    monkeypatch.setattr(m, "_session", None)
    assert _predict(_avi(12)).status_code == 200


def test_videos_with_huge_frames_are_refused(monkeypatch):
    monkeypatch.setattr(common, "MAX_FRAME_PIXELS", 100)
    r = _predict(_avi(5))
    assert r.status_code == 422 and "larger" in r.json()["detail"]
