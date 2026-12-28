"""Everything the farmer pages show, in simple states instead of model outputs.

Rules
  * unknown stays unknown: without a live picture the counts are None, never 0
  * a sound is only called calm/stressed when it was probably an animal (barn noise is not judged)
  * behaviour alone never raises a warning: there is no validated rule for "unusual" behaviour in this project
"""
import time
from collections import deque
from datetime import datetime, timedelta, timezone

from backend import config
from backend.database import db
from backend.services import alerts, cctv_service, live_service

SOUND_VALID_S = 600       # how long a heard call stays on the home page
ALERT_VALID_H = 24        # an unread camera alert keeps the status red this long
WEAK_ANIMAL_SCORE = 0.05  # uploads: same limit as the existing warning in audio_service
_sounds = deque(maxlen=60)  # (monotonic time, clip start, hearing result)


def hearing(audio, source="upload"):
    """state: not_provided | failed | quiet | no_call | calm | stressed; call: high | low | None"""
    status = (audio or {}).get("status") or "not_provided"
    if status != "completed":
        return dict(state="failed" if status == "failed" else "not_provided", call=None)
    rows = [w for w in audio.get("timeline", []) if w.get("active")]
    if not rows:
        return dict(state="quiet", call=None)
    need = config.CCTV_ALERT_ANIMAL_SCORE if source == "cctv" else WEAK_ANIMAL_SCORE
    rows = [w for w in rows if w.get("cattle_sound_score") is None and source != "cctv"
            or (w.get("cattle_sound_score") or 0) >= need]
    if not rows:
        return dict(state="no_call", call=None)
    positive = {}
    for key in ("stress", "call_type"):
        m = (audio.get("models") or {}).get(key) or {}
        if not m.get("available"):
            continue
        if source == "cctv":  # judge only the windows that sounded like an animal
            ps = [w[f"p_{m['positive_label']}"] for w in rows if w.get(f"p_{m['positive_label']}") is not None]
            if ps:
                positive[key] = sum(ps) / len(ps) >= m["threshold"]
        elif m.get("prediction"):
            positive[key] = m["prediction"] == m["positive_label"]
    if "stress" not in positive:
        return dict(state="failed", call=None)
    call = None if "call_type" not in positive else "high" if positive["call_type"] else "low"
    return dict(state="stressed" if positive["stress"] else "calm", call=call)


def note_clip(captured_at, audio):
    """Called by the worker when a camera clip has been analysed."""
    _sounds.append((time.monotonic(), captured_at, hearing(audio, "cctv")))


def sound_now():
    """The most important sound of the last minutes, or None when nothing was analysed."""
    recent = [(at, h) for t, at, h in list(_sounds) if time.monotonic() - t <= SOUND_VALID_S]
    for wanted in (("stressed",), ("calm",)):
        for at, h in reversed(recent):
            if h["state"] in wanted:
                return dict(h, at=at)
    return dict(recent[-1][1], at=recent[-1][0]) if recent else None


def camera_state():
    if not cctv_service.configured():
        return "not_set_up"
    r = cctv_service.recorder
    if not r.running:
        return "off"
    if r.state == "online" and live_service.view.fresh:
        return "online"
    return "connecting" if r.state == "connecting" else "offline"


RECENT_DAYS = 7  # the home page and the red number only show alerts of the last days


def farm_alerts(limit=50):
    """One entry per event, newest first. Sending a message again is not a new event, and a cow that keeps calling
    makes one entry (ids = all alerts in it) as long as the camera alerts follow each other within the cooldown."""
    out, seen = [], set()
    for a in db.farm_alerts(500):
        if a["job_id"] and a["job_id"] in seen:
            continue
        seen.add(a["job_id"])
        offline = a["rule"] == "camera_offline"
        at = datetime.fromisoformat(a["captured_at"] or a["created_at"])
        last = next((x for x in reversed(out) if x["source"] == "cctv" and x["level"] == "red"), None)
        if (a["source"] == "cctv" and last and last["seen"] == bool(a["seen_at"])
                and (last["first"] - at).total_seconds() <= config.CCTV_ALERT_COOLDOWN_S):
            last.update(first=at, ids=[*last["ids"], a["id"]], message_sent=last["message_sent"] or a["status"] == "sent")
            continue
        out.append(dict(id=a["id"], ids=[a["id"]], first=at, job_id=a["job_id"] if a["source"] else None, seen=bool(a["seen_at"]),
                        kind="camera_offline" if offline else "stress_call", level="grey" if offline else "red",
                        source="cctv" if offline else a["source"] or "deleted", at=a["captured_at"] or a["created_at"],
                        file=a["video_name"] or a["audio_name"] if a["source"] == "upload" else None,
                        message_sent=a["status"] == "sent"))
    return out[:limit]


def mark_seen(alert_id):
    group = next((a["ids"] for a in farm_alerts(500) if alert_id in a["ids"]), [])
    return sum(db.mark_alert_seen(i) for i in group)


def summary():
    cam = camera_state()
    view = live_service.view
    live = view.counts() if cam == "online" else None
    newest = datetime.now(timezone.utc) - timedelta(days=RECENT_DAYS)
    items = [a for a in farm_alerts(30) if datetime.fromisoformat(a["at"]) >= newest]
    since = datetime.now(timezone.utc) - timedelta(hours=ALERT_VALID_H)
    concern = next((a for a in items if a["source"] == "cctv" and a["level"] == "red" and not a["seen"]
                    and datetime.fromisoformat(a["at"]) >= since), None)
    sound = sound_now()
    if concern:
        level, reason = "red", "stress_call"
    elif cam != "online":
        level, reason = "grey", f"camera_{cam}"
    elif view.error:
        level, reason = "grey", "monitoring_interrupted"
    elif live is None:
        level, reason = "grey", "starting"
    elif sound and sound["state"] == "stressed":
        level, reason = "orange", "stressed_sound"
    else:
        level, reason = "green", "ok"
    return dict(level=level, reason=reason, alert_id=concern["id"] if concern else None, camera=cam, live=live,
                sound=sound, alerts=items[:3], unseen=sum(not a["seen"] for a in items),
                telegram=alerts.telegram_configured(), at=db.now())


def activity(day=None):
    """One calendar day (local time) from the per-minute averages of the live view."""
    start = (datetime.strptime(day, "%Y-%m-%d") if day else datetime.now()).replace(
        hour=0, minute=0, second=0, microsecond=0)
    utc = [d.astimezone(timezone.utc).isoformat(timespec="seconds") for d in (start, start + timedelta(days=1))]
    rows = db.live_stats(*utc)
    names = list(live_service.BEHAVIORS.values())
    sums = {k: sum(r[k] for r in rows) for k in names}
    total = sum(sums.values())
    with_cows = [r["cows"] for r in rows if r["cows"] >= 0.5]
    end = start + timedelta(days=1)
    events = [a for a in farm_alerts(500) if a["source"] == "cctv" and start.astimezone() <= datetime.fromisoformat(a["at"]) < end.astimezone()]
    return dict(day=start.strftime("%Y-%m-%d"), minutes=len(rows), minutes_with_cows=len(with_cows),
                average_cows=round(sum(with_cows) / len(with_cows), 1) if with_cows else None,
                most_cows=round(max(with_cows)) if with_cows else None,
                shares={k: round(v / total, 3) for k, v in sums.items()} if total else None,
                concerns=sum(a["level"] == "red" for a in events),
                camera_outages=sum(a["kind"] == "camera_offline" for a in events))


def job_view(job):
    """Simple result of one uploaded recording or camera clip."""
    r = job.get("result") or {}
    v, a = r.get("video") or {}, r.get("audio") or {}
    source = job.get("source") or "upload"
    video = dict(state=v.get("status") or "not_provided", cows=None, shares=None, confirmed=None)
    if v.get("status") == "completed":
        fr = (v.get("behavior") or {}).get("observation_fractions") or {}
        known = {s: fr.get(k, 0) for k, s in live_service.BEHAVIORS.items()}
        total = sum(known.values())
        video.update(cows=v["detection"]["max_cows_in_frame"], live=bool(v.get("live")),
                     shares={k: round(x / total, 3) for k, x in known.items()} if total else None,
                     confirmed=(v.get("animal_check") or {}).get("confirmed"))
    sound = hearing(a, source)
    if a.get("sides"):
        sound["sides"] = {k: hearing(dict(a, timeline=[w for w in a["timeline"] if w["side"] == k],
                                          models=s["models"]), source) for k, s in a["sides"].items()}
    if (r.get("alert") or {}).get("triggered"):
        level = "red"
    elif sound["state"] == "stressed":
        level = "orange"
    elif sound["state"] == "calm" or video["cows"] and video["confirmed"] is not False:
        level = "green"
    else:
        level = "grey"
    return dict(level=level, video=video, sound=sound)
