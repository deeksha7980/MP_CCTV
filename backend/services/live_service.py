"""Live cow view: newest camera frame -> detector + ByteTrack -> behaviour -> boxes, IDs and counts.

CPU-only design
  * the camera reader calls offer() for every frame; only the newest one is kept, so slow analysis drops frames
    instead of falling behind
  * behaviour is classified for at most LIVE_CROPS_PER_STEP cows per step, those with the oldest label first
  * the picture shown is always the newest frame, with the latest known boxes on top
Uses the same models and helper functions as the upload analysis; nothing here is trained or tuned separately.
"""
import logging
import threading
import time
from collections import Counter, deque
from datetime import datetime, timedelta, timezone

import cv2
import numpy as np

from backend import config
from backend.database import db
from backend.services.model_registry import registry
from backend.services.video_service import animal_score, classify_crops, cow_class_id, detect_cows, draw_boxes

log = logging.getLogger("cowcare.live")
W, H = 1280, 720
FRAME_BYTES = W * H * 3
FRESH_S = 5            # a picture older than this is not "live"
FROZEN_S = 20          # the camera prints a clock into the picture, so identical frames mean it is frozen
TRACK_KEEP_S = 1.5     # a cow stays counted this long after its last detection ...
TRACK_KEEP_STEPS = 3   # ... and for this many looks, however slow the computer is at the moment
MIN_HITS = 3           # a box must be seen this often before it counts as a cow
CHECK_EVERY_S = 10     # second opinion: does the general model see any animal?
RECHECK_S = 2          # sooner while boxes are hidden because no animal was confirmed
CONFIRM_HOLD_S = 600   # one confirmation is valid this long
BEHAVIORS = {"Standing": "standing", "Lying_Down": "resting", "Foraging": "eating", "Drinking_Water": "drinking",
             "Rumination": "ruminating"}


class LiveView:
    def __init__(self):
        self._new = threading.Condition()
        self._run = threading.Event()
        self._thread = None
        self.reset()

    def reset(self):
        self._frame, self._seq, self._frame_at = None, 0, 0.0
        self._thumb, self._changed_at = None, 0.0
        self._tracks = {}
        self._checks = deque(maxlen=200)     # (monotonic time, best animal score)
        self._history = deque(maxlen=6000)   # (UTC time, Counter of behaviours) for the clip window
        self._steps = deque(maxlen=20)
        self._processed_at = 0.0
        self._looks = 0                      # since the tracker (re)started
        self._minute = None
        self._jpeg = (None, None)
        self.error = None

    # ---- camera side ----
    def offer(self, frame):
        now = time.monotonic()
        thumb = frame[::16, ::16].copy()
        if self._thumb is None or not np.array_equal(thumb, self._thumb):
            self._changed_at = now
        with self._new:
            self._thumb, self._frame, self._frame_at = thumb, frame, now
            self._seq += 1
            self._new.notify_all()

    @property
    def fresh(self):
        return self._frame is not None and time.monotonic() - self._frame_at < FRESH_S

    @property
    def frozen(self):
        return self._frame is not None and time.monotonic() - self._changed_at > FROZEN_S

    # ---- worker ----
    def start(self):
        self.reset()
        self._run.set()
        self._thread = threading.Thread(target=self._loop, name="cowcare-live", daemon=True)
        self._thread.start()

    def stop(self):
        self._run.clear()
        with self._new:
            self._new.notify_all()
        if self._thread:
            self._thread.join(10)
        self._flush_minute()

    def _loop(self):
        detector, last_seq, last_t = None, 0, 0.0
        while self._run.is_set():
            with self._new:
                self._new.wait_for(lambda: self._seq != last_seq or not self._run.is_set(), timeout=2)
                frame, seq = self._frame, self._seq
            if not self._run.is_set() or seq == last_seq or frame is None:
                continue
            last_seq = seq
            t0 = time.monotonic()
            try:
                if detector is None or t0 - last_t > 10:  # first frame, or the camera was away: old IDs are meaningless
                    detector = registry.new_detector()
                    if detector is None:
                        raise RuntimeError(f"cow detector weights missing: {config.YOLO_WEIGHTS}")
                    cow_cls = cow_class_id(detector)
                    for load in (registry.behavior_heads, registry.crop_embedder, registry.scene_checker):
                        load()  # before the first step, so that no step is held up by loading
                    self._tracks, self._looks = {}, 0
                self.step(detector, cow_cls, frame)
                self.error = None
            except Exception as e:
                log.exception("live analysis failed")
                self.error = f"{type(e).__name__}: {e}"
                detector = None
                time.sleep(2)
            last_t = time.monotonic()
            spare = 1 / config.LIVE_MAX_STEPS_PER_S - (last_t - t0)
            if spare > 0:
                time.sleep(spare)

    def step(self, detector, cow_cls, frame):
        now = time.monotonic()
        tracks = {k: dict(v, missed=v["missed"] + 1) for k, v in self._tracks.items()
                  if now - v["seen"] <= TRACK_KEEP_S or v["missed"] < TRACK_KEEP_STEPS}
        for d in detect_cows(detector, frame, cow_cls):
            if d["track_id"] is None:
                continue
            t = tracks.setdefault(d["track_id"], dict(hits=0, probs=deque(maxlen=5), labelled=0.0))
            t.update(box=d["box"], conf=d["conf"], seen=now, missed=0, hits=t["hits"] + 1)
        heads = registry.behavior_heads()
        todo = sorted((k for k, t in tracks.items() if t["hits"] >= MIN_HITS and t["seen"] == now),
                      key=lambda k: tracks[k]["labelled"])[:config.LIVE_CROPS_PER_STEP]
        if heads and todo:
            P = classify_crops(frame, np.array([tracks[k]["box"] for k in todo]), heads)[0]
            classes = list(heads["primary"].classes_)
            for k, p in zip(todo, P):
                t = tracks[k]
                t["probs"].append(p)
                mean = np.mean(t["probs"], axis=0)
                t.update(behavior=classes[int(mean.argmax())], behavior_conf=float(mean.max()), labelled=now)
        self._tracks = tracks
        wait = RECHECK_S if self.confirmed is False else CHECK_EVERY_S
        if (not self._checks or now - self._checks[-1][0] >= wait) and self._active():
            s = animal_score(frame)
            if s is not None:
                self._checks.append((now, s))
        self._looks += 1
        self._processed_at = time.monotonic()
        self._steps.append(self._processed_at)
        if self._looks >= MIN_HITS:
            self._record()

    def _active(self):
        return {k: t for k, t in self._tracks.items() if t["hits"] >= MIN_HITS}

    @property
    def confirmed(self):
        """True/False = the general model saw / did not see an animal recently; None = not checked."""
        now = time.monotonic()
        recent = [s for t, s in list(self._checks) if now - t <= CONFIRM_HOLD_S]
        return max(recent) >= config.SCENE_CHECK_MIN_SCORE if recent else None

    def _visible(self):
        """Boxes that are shown and counted: none while no animal is confirmed."""
        return {} if self.confirmed is False else self._active()

    # ---- results ----
    def counts(self):
        """Current numbers, or None when there is no live analysis (never a made-up zero)."""
        if not self.fresh or self._looks < MIN_HITS or time.monotonic() - self._processed_at > FRESH_S:
            return None
        c = Counter(t.get("behavior") for t in self._visible().values())
        steps = list(self._steps)
        return dict(total=sum(c.values()), **{v: c.get(k, 0) for k, v in BEHAVIORS.items()},
                    cows=[dict(id=k, doing=BEHAVIORS.get(t.get("behavior"))) for k, t in sorted(self._visible().items())],
                    unconfirmed=bool(self._active()) and self.confirmed is False,
                    steps_per_s=round((len(steps) - 1) / max(1e-3, steps[-1] - steps[0]), 1) if len(steps) > 1 else None)

    def jpeg(self):
        """Newest frame with boxes, cow numbers and behaviours; None when the picture is not live."""
        frame, seq = self._frame, self._seq
        if frame is None or not self.fresh:
            return None
        if self._jpeg[0] == seq:
            return self._jpeg[1]
        out = frame.copy()
        draw_boxes(out, [dict(t, track_id=k) for k, t in self._visible().items()], text_scale=0.7)
        ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 75])
        if not ok:
            return None
        self._jpeg = (seq, buf.tobytes())
        return self._jpeg[1]

    def _record(self):
        now = datetime.now(timezone.utc)
        c = Counter(t.get("behavior") for t in self._visible().values())
        self._history.append((now, c))
        minute = now.replace(second=0, microsecond=0)
        if self._minute and self._minute["minute"] != minute:
            self._flush_minute()
        if not self._minute:
            self._minute = dict(minute=minute, n=0, sums=Counter())
        self._minute["n"] += 1
        self._minute["sums"].update({v: c.get(k, 0) for k, v in BEHAVIORS.items()})
        self._minute["sums"]["cows"] += sum(c.values())

    def _flush_minute(self):
        m, self._minute = self._minute, None
        if m and m["n"]:
            db.add_live_stats(m["minute"].isoformat(timespec="seconds"),
                              {k: round(m["sums"][k] / m["n"], 3) for k in ("cows", *BEHAVIORS.values())})

    def window(self, start, seconds):
        """Behaviour seen live during a recorded clip, in the shape the existing score uses (None if no cows)."""
        end = start + timedelta(seconds=seconds)
        total = Counter()
        cows = []
        for t, c in list(self._history):
            if start <= t <= end:
                total.update({k: v for k, v in c.items() if k})
                cows.append(sum(c.values()))
        n = sum(total.values())
        if not n:
            return None
        return dict(status="completed", live=True, detection=dict(max_cows_in_frame=max(cows)),
                    behavior=dict(available=True, observation_fractions={k: round(v / n, 4) for k, v in total.items()}))


view = LiveView()
