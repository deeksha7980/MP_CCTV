"""Farmer pages: live counts, simple states, alerts, daily numbers, left/right sound."""
import time
from collections import Counter, deque
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import cv2
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend import config
from backend.database import db
from backend.services import alerts, farm_service as farm, live_service as live
from backend.services.model_registry import registry

BARN = config.CBVD_ROOT / "videos" / "videos" / "196.mp4"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.sqlite3")
    monkeypatch.setenv("COWCARE_NO_WARMUP", "1")
    db.init_db()
    live.view.reset()
    farm._sounds.clear()
    return monkeypatch


@pytest.fixture
def online(env):
    env.setattr(config, "CCTV_RTSP_MAIN_URL", "rtsp://u:s3cret@host/x")
    env.setattr(farm.cctv_service, "recorder", SimpleNamespace(running=True, state="online"))
    live.view.offer(np.random.randint(0, 255, (live.H, live.W, 3), np.uint8))
    live.view._processed_at, live.view._looks = time.monotonic(), live.MIN_HITS
    return env


def track(behavior, hits=5):
    return dict(missed=0, hits=hits, probs=deque(), labelled=0.0, seen=time.monotonic(), box=[10, 10, 200, 200], conf=.9, behavior=behavior)


def audio(p_stress=0.9, p_hfc=0.9, animal=0.9, active=True):
    def m(pos, p):
        return dict(available=True, positive_label=pos, threshold=0.5, prediction=pos if p >= .5 else "other")
    return dict(status="completed", models=dict(stress=m("stressed", p_stress), call_type=m("HFC", p_hfc)),
                timeline=[dict(active=active, p_stressed=p_stress, p_HFC=p_hfc, cattle_sound_score=animal, start_s=0, end_s=2)])


def test_no_live_picture_means_unknown_not_zero(env):
    env.setattr(config, "CCTV_RTSP_MAIN_URL", "")
    s = farm.summary()
    assert s["live"] is None and s["level"] == "grey" and s["reason"] == "camera_not_set_up" and s["sound"] is None


def test_old_picture_is_not_live(online):
    assert farm.summary()["live"]["total"] == 0 and live.view.jpeg()
    live.view._frame_at -= live.FRESH_S + 1
    s = farm.summary()
    assert s["live"] is None and s["camera"] == "offline" and live.view.jpeg() is None


def test_no_numbers_until_the_first_looks_are_done(online):
    live.view._looks = 1
    assert farm.summary()["live"] is None and farm.summary()["reason"] == "starting"


def test_counts_and_unconfirmed_boxes(online):
    live.view._tracks = {1: track("Standing"), 2: track("Lying_Down"), 3: track("Foraging"), 4: track("Standing", hits=1)}
    c = live.view.counts()
    assert (c["total"], c["standing"], c["resting"], c["eating"], c["drinking"]) == (3, 1, 1, 1, 0)
    live.view._checks.append((time.monotonic(), 0.0))  # the general model sees no animal: nothing is counted
    c = live.view.counts()
    assert c["total"] == 0 and c["unconfirmed"]


def test_status_levels(online):
    assert farm.summary()["level"] == "green"
    farm.note_clip(db.now(), audio(animal=0.1))  # barn noise is not judged
    assert farm.summary()["sound"]["state"] == "no_call" and farm.summary()["level"] == "green"
    farm.note_clip(db.now(), audio())
    assert farm.summary()["level"] == "orange"
    db.create_job("a" * 32, audio_name="x", audio_path="x", source="cctv", captured_at=db.now())
    db.add_alert("a" * 32, alerts.RULE, None, "not_configured", "m")
    s = farm.summary()
    assert s["level"] == "red" and s["unseen"] == 1
    db.mark_alert_seen(s["alert_id"])
    assert farm.summary()["level"] == "orange"
    live.view.error = "RuntimeError: x"
    assert farm.summary()["reason"] == "monitoring_interrupted"


def test_alert_from_an_upload_does_not_change_the_live_status(online):
    db.create_job("b" * 32, audio_name="old.wav", audio_path="x")
    db.add_alert("b" * 32, alerts.RULE, None, "sent", "m")
    s = farm.summary()
    assert s["level"] == "green" and s["alerts"][0]["source"] == "upload" and s["alerts"][0]["file"] == "old.wav"


def test_daily_numbers(env):
    now = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
    for i, cows in enumerate((2, 4, 0)):
        db.add_live_stats((now + timedelta(minutes=i)).isoformat(timespec="seconds"),
                          dict(cows=cows, standing=cows / 2, resting=cows / 2, eating=0, drinking=0, ruminating=0))
    d = farm.activity()
    assert (d["minutes"], d["average_cows"], d["most_cows"]) == (3, 3.0, 4)
    assert d["shares"]["standing"] == 0.5 and sum(d["shares"].values()) == 1
    assert farm.activity("2020-01-01")["shares"] is None


def test_live_behaviour_is_used_for_the_combined_score(env):
    from backend.services.scoring import combined_score
    now = datetime.now(timezone.utc)
    live.view._history.append((now, Counter(Standing=2, Lying_Down=2)))
    w = live.view.window(now - timedelta(seconds=5), 30)
    assert combined_score(w, None)["video_component"] == 0.75
    assert live.view.window(now + timedelta(hours=1), 30) is None


def test_alert_message_is_plain_language(env, tmp_path):
    f = tmp_path / "a.wav"
    f.write_bytes(b"x")
    msg = alerts.process_job_alert("j", f, audio(), source="cctv", captured_at=db.now())["message"]
    assert "What to do" in msg and "not a medical diagnosis" in msg
    assert not any(x in msg for x in ("HFC", "P(", "Rule", "0.9"))


def test_api_never_shows_the_camera_password(online):
    from backend.api.main import app
    env = online
    env.setattr(farm.cctv_service, "status", lambda: {})
    env.setattr(farm.cctv_service, "shutdown", lambda: None)
    env.setattr(config, "CCTV_AUTOSTART", 0)
    with TestClient(app) as c:
        assert "s3cret" not in c.get("/api/farm/summary").text
        assert c.get("/api/cctv/frame.jpg").headers["content-type"] == "image/jpeg"
        assert c.get("/api/farm/activity?day=2026-13-45").status_code == 400
        assert c.post("/api/farm/alerts/999/seen").json() == {"changed": 0}


def test_left_and_right_recordings():
    from backend.services.audio_service import analyze_audio, analyze_two_sides
    cr = pd.read_csv(config.MANIFEST_DIR / "cowrumia.csv")
    t = cr[cr.split == "test"]
    a, b = (t[t.label == k].path.iloc[0] for k in ("stressed", sorted(set(t.label) - {"stressed"})[0]))
    r = analyze_two_sides(a, b)
    single = analyze_audio(a)
    assert r["sides"]["left"]["models"]["stress"]["prediction"] == single["models"]["stress"]["prediction"]
    assert {w["side"] for w in r["timeline"]} == {"left", "right"}
    v = farm.job_view(dict(source="upload", result=dict(audio=r)))
    assert set(v["sound"]["sides"]) == {"left", "right"} and v["video"]["state"] == "not_provided"


@pytest.mark.skipif(not BARN.exists(), reason="CBVD-5 test video not found")
def test_live_view_finds_cows_in_barn_pictures(env):
    detector = registry.new_detector()
    cap = cv2.VideoCapture(str(BARN))
    for i in range(24):
        ok, frame = cap.read()
        if i % 4 == 0:
            frame = cv2.resize(frame, (live.W, live.H))
            live.view.offer(frame)
            live.view.step(detector, live.cow_class_id(detector), frame)
    cap.release()
    c = live.view.counts()
    assert c["total"] >= 1 and any(x["doing"] for x in c["cows"]) and live.view.jpeg()[:2] == b"\xff\xd8"


def test_slow_computer_does_not_lose_cows(env):
    """An upload being analysed at the same time makes the steps slow; the cows must stay counted."""
    env.setattr(live, "detect_cows", lambda *a: [dict(box=[10, 10, 90, 90], conf=.9, track_id=1)])
    env.setattr(live, "animal_score", lambda f: 0.9)
    env.setattr(registry, "behavior_heads", lambda: None)
    frame = np.zeros((live.H, live.W, 3), np.uint8)
    for _ in range(4):
        live.view.offer(frame)
        live.view.step(None, 0, frame)
        live.view._tracks[1]["seen"] -= 4  # as if the next step came 4 s later
    assert live.view.counts()["total"] == 1
    env.setattr(live, "detect_cows", lambda *a: [])
    for _ in range(live.TRACK_KEEP_STEPS + 1):
        live.view.step(None, 0, frame)
    assert live.view.counts()["total"] == 0


def test_repeated_camera_alerts_are_one_event(env):
    now = datetime.now(timezone.utc)
    for i, minutes in enumerate((60, 2, 1, 0)):  # one earlier event, then three clips in a row
        jid = str(i) * 32
        db.create_job(jid, audio_name="x", audio_path="x", source="cctv",
                      captured_at=(now - timedelta(minutes=minutes)).isoformat(timespec="seconds"))
        db.add_alert(jid, alerts.RULE, None, "cooldown", "m")
    a = farm.farm_alerts()
    assert [len(x["ids"]) for x in a] == [3, 1]
    assert farm.mark_seen(a[0]["id"]) == 3 and [x["seen"] for x in farm.farm_alerts()] == [True, False]


def test_old_alerts_are_not_shown_as_recent(env):
    jid = "c" * 32
    db.create_job(jid, audio_name="x", audio_path="x")
    db.add_alert(jid, alerts.RULE, None, "sent", "m")
    with db.connect() as con:
        con.execute("UPDATE alerts SET created_at='2020-01-01T00:00:00+00:00'")
    s = farm.summary()
    assert s["alerts"] == [] and s["unseen"] == 0 and len(farm.farm_alerts()) == 1


def test_general_model_adds_cows_without_doubling(env):
    """The barn detector's boxes stay as they are; only cows that it missed are added."""
    import torch
    from ultralytics.engine.results import Results
    img = np.zeros((100, 100, 3), np.uint8)
    found = torch.tensor([[12., 12, 38, 38, .9, 19], [60, 60, 90, 90, .5, 19]])
    general = SimpleNamespace(predict=lambda *a, **k: [SimpleNamespace(boxes=SimpleNamespace(data=found))])
    env.setattr(registry, "scene_checker", lambda: general)
    r = Results(img, path="", names={0: "cow"}, boxes=torch.tensor([[10., 10, 40, 40, .8, 0]]))
    registry._add_general_cows(SimpleNamespace(results=[r]))
    assert r.boxes.xyxy.tolist() == [[10, 10, 40, 40], [60, 60, 90, 90]] and set(r.boxes.cls.tolist()) == {0}
