"""Live CCTV service: clip -> job rules, back-pressure, retention, password masking, API without a camera."""
import subprocess
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend import config
from backend.database import db
from backend.services import cctv_service as cs
from backend.services import live_service as live


@pytest.fixture
def env(tmp_path, monkeypatch):
    for name in ("UPLOADS_DIR", "JOBS_DIR", "CCTV_DIR"):
        d = tmp_path / name
        d.mkdir()
        monkeypatch.setattr(config, name, d)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.sqlite3")
    monkeypatch.setattr(config, "CCTV_VIDEO_EVERY_S", 120)  # these tests cover the optional video analysis of clips
    db.init_db()
    queued = []
    monkeypatch.setattr(cs.jobs, "enqueue", queued.append)
    return queued


def clip(second, audio=True):
    p = cs.recordings_dir() / f"seg_20261225_1200{second:02d}.mp4"
    cmd = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=64x64:d=1"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=d=1"]
    subprocess.run([*cmd, str(p)], check=True)
    return p


def test_mask_hides_password():
    out = cs.mask("[rtsp] rtsp://cowcare:s3cret@192.168.1.108:554/x: 401 Unauthorized")
    assert "s3cret" not in out and "cowcare:***@192.168.1.108" in out


def test_first_clip_gets_video_next_clip_audio_only(env):
    r = cs.Recorder()
    a = db.get_job(r.handle_clip(clip(0), 30))
    b = db.get_job(r.handle_clip(clip(30), 30))
    assert a["video_path"] and a["audio_path"] and a["source"] == "cctv" and a["captured_at"]
    assert not b["video_path"] and b["audio_path"]
    assert env == [a["id"], b["id"]] and not list(cs.recordings_dir().iterdir())


def test_video_waits_until_previous_video_is_done(env):
    r = cs.Recorder()
    first = r.handle_clip(clip(0), 30)
    r._last_video -= 10_000  # the interval has passed, but the first video job is still queued
    assert not db.get_job(r.handle_clip(clip(30), 30))["video_path"]
    db.update_job(first, status="completed")
    assert db.get_job(r.handle_clip(clip(31), 30))["video_path"]


def test_clips_are_skipped_when_worker_is_behind(env, monkeypatch):
    monkeypatch.setattr(config, "CCTV_MAX_PENDING", 1)
    r = cs.Recorder()
    assert r.handle_clip(clip(0), 30)
    p = clip(30)
    assert r.handle_clip(p, 30) is None and r.skipped == 1 and not p.exists()


def test_camera_without_microphone(env):
    r = cs.Recorder()
    j = db.get_job(r.handle_clip(clip(0, audio=False), 30))
    assert j["video_path"] and not j["audio_path"]
    assert r.handle_clip(clip(30, audio=False), 30) is None


def test_retention_keeps_uploads_alerts_and_recent_jobs(env):
    old = (datetime.now(timezone.utc) - timedelta(hours=config.CCTV_RETENTION_HOURS + 1)).isoformat(timespec="seconds")
    for jid, source, alert in (("old", "cctv", "not_triggered"), ("oldalert", "cctv", "sent"),
                               ("upload", "upload", None), ("new", "cctv", None)):
        db.create_job(jid, audio_name="a", audio_path="a", source=source)
        db.update_job(jid, status="completed", alert_status=alert)
        (config.UPLOADS_DIR / jid).mkdir()
        (config.UPLOADS_DIR / jid / "video.mp4").write_bytes(b"x")
    with db.connect() as con:
        con.execute("UPDATE jobs SET created_at=? WHERE id != 'new'", (old,))
    assert cs.prune() == 1
    assert {j["id"] for j in db.list_jobs()[0]} == {"oldalert", "upload", "new"}
    assert not (config.UPLOADS_DIR / "old").exists()


def test_retention_size_limit_removes_oldest_first(env, monkeypatch):
    monkeypatch.setattr(config, "CCTV_MAX_GB", 1.5e-6)  # 1500 bytes
    for i, jid in enumerate(("first", "second")):
        db.create_job(jid, audio_name="a", audio_path="a", source="cctv")
        db.update_job(jid, status="completed")
        (config.UPLOADS_DIR / jid).mkdir()
        (config.UPLOADS_DIR / jid / "video.mp4").write_bytes(b"x" * 1000)
        with db.connect() as con:
            con.execute("UPDATE jobs SET created_at=? WHERE id=?",
                        ((datetime.now(timezone.utc) - timedelta(minutes=9 - i)).isoformat(), jid))
    assert cs.prune() == 1 and [j["id"] for j in db.list_jobs()[0]] == ["second"]


def test_api_without_camera(monkeypatch):
    monkeypatch.setenv("COWCARE_NO_WARMUP", "1")
    monkeypatch.setattr(config, "CCTV_RTSP_MAIN_URL", "")
    from backend.api.main import app
    with TestClient(app) as c:
        s = c.get("/api/cctv/status").json()
        assert s["configured"] is False and s["state"] == "stopped"
        assert c.post("/api/cctv/start").status_code == 409
        assert c.get("/api/cctv/frame.jpg").status_code == 409


def test_barn_noise_does_not_alert_on_camera_but_uploads_are_unchanged():
    from backend.services.alerts import evaluate_rule
    models = {"stress": dict(available=True, positive_label="stressed"),
              "call_type": dict(available=True, positive_label="HFC")}
    window = dict(active=True, p_stressed=0.9, p_HFC=0.9, cattle_sound_score=0.1)
    r = dict(status="completed", models=models, timeline=[window])
    assert evaluate_rule(r, "cctv")[0] == [] and evaluate_rule(r)[0] == [window]
    window["cattle_sound_score"] = 0.8
    assert evaluate_rule(r, "cctv")[0] == [window]


def test_by_default_clips_only_get_the_sound_analysis(env, monkeypatch):
    monkeypatch.setattr(config, "CCTV_VIDEO_EVERY_S", 0)
    j = db.get_job(cs.Recorder().handle_clip(clip(0), 30))
    assert j["audio_path"] and not j["video_path"]


def fake_camera(monkeypatch, code):
    """Replace ffmpeg by a small program that writes raw pictures."""
    import sys
    head = f"import sys,time,os; n={live.FRAME_BYTES}; w=sys.stdout.buffer\n"
    monkeypatch.setattr(cs, "record_cmd", lambda url, out, lst: [sys.executable, "-c", head + code, str(lst)])


def test_stalled_stream_is_restarted(env, monkeypatch):
    monkeypatch.setattr(cs, "STALL_S", 1)
    monkeypatch.setattr(cs, "FIRST_PICTURE_S", 2)
    fake_camera(monkeypatch, "time.sleep(60)")
    r = cs.Recorder()
    t0 = cs.time.monotonic()
    r._record_until_disconnect()  # returns only because the watchdog stops the silent process
    assert cs.time.monotonic() - t0 < 20 and "check the cable" in r.last_error


def test_frozen_picture_is_restarted(env, monkeypatch):
    monkeypatch.setattr(live, "FROZEN_S", 2)
    live.view.reset()
    fake_camera(monkeypatch, "while True: w.write(bytes(n)); w.flush(); time.sleep(.2)")
    r = cs.Recorder()
    r._record_until_disconnect()
    assert "frozen" in r.last_error


def test_pictures_and_clips_arrive_and_outage_is_reported_once(env, monkeypatch):
    name = clip(0).name
    fake_camera(monkeypatch, f"""
open(sys.argv[1], 'w').write('{name},0.0,30.0\\n')
for i in range(5): w.write(bytes([i]) * n); w.flush(); time.sleep(.3)""")
    live.view.reset()
    r = cs.Recorder()
    r._record_until_disconnect()
    assert r._got_picture and live.view.fresh and r.clips == 1 and len(env) == 1
    monkeypatch.setattr(cs, "OFFLINE_ALERT_S", 0)
    for _ in range(3):
        r._went_offline()
        cs.time.sleep(.05)
    assert [a["rule"] for a in db.list_alerts()] == ["camera_offline"]


def test_camera_check_timeout_never_shows_password():
    import sys
    from tools.camera_check import run_ff
    ok, _, err = run_ff([sys.executable, "-c", "import time; time.sleep(30)", "rtsp://u:s3cret@host/x"], 1)
    assert not ok and "s3cret" not in err


def test_animal_check_confirms_barn_and_rejects_picture_without_animals():
    import cv2
    import numpy as np
    from backend.services.video_service import animal_score
    if animal_score(np.zeros((64, 64, 3), np.uint8)) is None:
        pytest.skip("models/pretrained/yolo11n.pt missing")
    cap = cv2.VideoCapture(str(config.CBVD_ROOT / "videos" / "videos" / "196.mp4"))
    ok, barn = cap.read()
    cap.release()
    assert ok and animal_score(barn) >= config.SCENE_CHECK_MIN_SCORE
    stripes = np.full((360, 640, 3), 230, np.uint8)
    stripes[:, ::40] = 20
    assert animal_score(stripes) < config.SCENE_CHECK_MIN_SCORE
