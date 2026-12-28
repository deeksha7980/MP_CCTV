"""CCTV: one RTSP connection that feeds both the live view and the recorder.

  camera -> ffmpeg -+-> 1280x720 frames -> live_service (boxes, cow numbers, behaviour, counts)
                    +-> 30 s MP4 clips  -> ordinary jobs (source='cctv') -> existing audio models + alerts

* One connection only: the camera link may be slow (10 Mbit/s).
* If the worker falls behind, clips are skipped (and counted), never piled up.
* ffmpeg is restarted, with a growing delay, when the camera drops, sends nothing for STALL_S seconds or freezes.
* Clips move into uploads/<job_id>/, so a job owns its recording; prune() applies the age and disk limits.
* The camera password stays in this process and the ffmpeg command line; every message passes through mask().
"""
import logging
import re
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from backend import config
from backend.database import db
from backend.services import jobs, live_service
from backend.services.video_service import ffprobe

log = logging.getLogger("cowcare.cctv")
RTSP_IN = ["-rtsp_transport", "tcp", "-timeout", "8000000"]  # 8 s without data = connection lost
SEG_RE = re.compile(r"^seg_(\d{8}_\d{6})\.mp4$")
MIN_CLIP_S = 3.0
MAX_BACKOFF_S = 30
STALL_S = 15          # no picture for this long = restart
FIRST_PICTURE_S = 30  # allowed time until the first picture
OFFLINE_ALERT_S = 60  # tell the farmer when the camera has been away this long
KEEP_ALERTS = {"sent", "failed", "cooldown", "duplicate", "not_configured"}  # rule fired: never auto-deleted


def mask(text):
    """rtsp://user:secret@host/... -> rtsp://user:***@host/..."""
    return re.sub(r"(rtsp://[^:/@\s]+):[^@\s]*@", r"\1:***@", text or "")


def configured():
    return bool(config.CCTV_RTSP_MAIN_URL)


def recordings_dir():
    d = config.CCTV_DIR / "recordings"
    d.mkdir(parents=True, exist_ok=True)
    return d


def record_cmd(url, out_dir, list_file):
    w, h = live_service.W, live_service.H
    return ["ffmpeg", "-v", "error", *RTSP_IN, "-i", url, "-map", "0:v:0", "-map", "0:a:0?",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "96k",
            "-f", "segment", "-segment_time", str(config.CCTV_SEGMENT_S), "-reset_timestamps", "1", "-strftime", "1",
            "-segment_format", "mp4", "-segment_list", str(list_file), "-segment_list_type", "csv",
            str(out_dir / "seg_%Y%m%d_%H%M%S.mp4"),
            "-map", "0:v:0", "-an", "-vf", f"fps={config.LIVE_READ_FPS},scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,format=bgr24", "-f", "rawvideo", "pipe:1"]


def _drain_errors(proc, on_line):
    def run():
        for raw in proc.stderr:
            line = mask(raw.decode(errors="ignore").strip())
            if line:
                on_line(line)
    threading.Thread(target=run, name="cowcare-cctv-stderr", daemon=True).start()


def _stop_process(proc, graceful):
    if proc.poll() is not None:
        return
    if graceful:
        try:
            proc.stdin.write(b"q")  # lets ffmpeg close the current MP4 properly
            proc.stdin.flush()
            proc.wait(8)
            return
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    proc.terminate()


class Recorder:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._proc = None
        self._reset()

    def _reset(self):
        self.state = "stopped"  # stopped | connecting | online | reconnecting
        self.offline_since = None
        self.last_error = None
        self.started_at = None
        self.last_clip_at = None
        self.clips = self.skipped = self.reconnects = 0
        self._got_picture = self._offline_logged = False
        self._last_video = None
        self._last_prune = 0.0

    @property
    def running(self):
        return bool(self._thread and self._thread.is_alive())

    def start(self):
        if not configured():
            raise ValueError("CCTV_RTSP_MAIN_URL is not set in .env")
        if not shutil.which("ffmpeg"):
            raise ValueError("FFmpeg was not found on PATH")
        with self._lock:
            if self.running:
                return
            self._reset()
            self._stop.clear()
            self.state = "connecting"
            self.started_at = db.now()
            live_service.view.start()
            self._thread = threading.Thread(target=self._loop, name="cowcare-cctv", daemon=True)
            self._thread.start()

    def stop(self):
        with self._lock:
            self._stop.set()
            if self._proc:
                _stop_process(self._proc, graceful=True)
            if self._thread:
                self._thread.join(15)
            live_service.view.stop()
            self.state = "stopped"

    def _set_error(self, line):
        self.last_error = line[-300:]

    def _loop(self):
        backoff = 2
        while not self._stop.is_set():
            self._got_picture = False
            try:
                self._record_until_disconnect()
            except Exception as e:
                log.exception("recorder error")
                self._set_error(mask(f"{type(e).__name__}: {e}"))
            if self._stop.is_set():
                break
            self._went_offline()
            self.state = "reconnecting"
            self.reconnects += 1
            backoff = 2 if self._got_picture else min(MAX_BACKOFF_S, backoff * 2)
            log.warning("camera stream ended (%s); retrying in %d s", self.last_error, backoff)
            self._stop.wait(backoff)
            self._went_offline()
        self.state = "stopped"

    def _went_offline(self):
        """Remember since when there is no picture; log one alert per outage once it lasts."""
        now = time.monotonic()
        if self.offline_since is None:
            self.offline_since, self._offline_logged = now, False
        elif not self._offline_logged and now - self.offline_since > OFFLINE_ALERT_S:
            self._offline_logged = True
            db.add_alert(None, "camera_offline", None, "logged", "camera not reachable", self.last_error)

    def _record_until_disconnect(self):
        out = recordings_dir()
        list_file = out / f"list_{uuid.uuid4().hex}.csv"  # ffmpeg appends one line per FINISHED clip
        proc = subprocess.Popen(record_cmd(config.CCTV_RTSP_MAIN_URL, out, list_file), stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self._proc = proc
        _drain_errors(proc, self._set_error)
        done, last = threading.Event(), [time.monotonic() + FIRST_PICTURE_S - STALL_S]

        def watchdog():  # a very slow or frozen stream never hits ffmpeg's own timeout
            while not done.wait(1):
                frozen = self._got_picture and live_service.view.frozen
                if frozen or time.monotonic() - last[0] > STALL_S:
                    self._set_error("the camera picture is frozen" if frozen else
                                    "no picture received - the camera link is too slow or damaged (check the cable)")
                    _stop_process(proc, graceful=False)
                    return

        def clips():  # own thread: queueing a clip must never hold up the live picture
            seen = 0
            while True:
                finished = done.wait(1)
                seen = self._new_clips(list_file, out, seen)
                if finished:
                    list_file.unlink(missing_ok=True)
                    return
        helpers = [threading.Thread(target=f, name=f"cowcare-cctv-{f.__name__}", daemon=True) for f in (watchdog, clips)]
        for h in helpers:
            h.start()
        if self._stop.is_set():  # stop() ran between the loop check and Popen
            _stop_process(proc, graceful=False)
        try:
            while len(raw := proc.stdout.read(live_service.FRAME_BYTES)) == live_service.FRAME_BYTES:
                last[0] = time.monotonic()
                live_service.view.offer(np.frombuffer(raw, np.uint8).reshape(live_service.H, live_service.W, 3))
                if not self._got_picture:
                    self._got_picture, self.state, self.last_error, self.offline_since = True, "online", None, None
        finally:
            _stop_process(proc, graceful=False)
            proc.wait(10)
            done.set()
            for h in helpers:
                h.join(10)
            self._proc = None

    def _new_clips(self, list_file, out, seen):
        lines = list_file.read_text().splitlines(keepends=True) if list_file.exists() else []
        for line in lines[seen:]:
            if not line.endswith("\n"):
                break  # still being written
            seen += 1
            parts = line.strip().rsplit(",", 2)
            try:
                self.handle_clip(out / Path(parts[0]).name, float(parts[2]) - float(parts[1]))
            except Exception as e:  # one bad clip must not stop the recording
                log.exception("could not queue clip %s", line.strip())
                self._set_error(mask(f"{type(e).__name__}: {e}"))
        return seen

    def handle_clip(self, path, duration_s):
        """Turn one finished clip into a job. Returns the job id, or None if the clip was dropped."""
        m = SEG_RE.match(path.name)
        if not m or not path.exists():
            return None
        if duration_s < MIN_CLIP_S:
            path.unlink(missing_ok=True)
            return None
        self.clips += 1
        self.last_clip_at = db.now()
        if time.monotonic() - self._last_prune > 300 or self._last_prune == 0:
            self._last_prune = time.monotonic()
            prune()
        pending = db.pending_jobs("cctv")
        if pending["total"] >= config.CCTV_MAX_PENDING:
            self.skipped += 1
            path.unlink(missing_ok=True)
            return None
        now = time.monotonic()
        # half a clip of tolerance: clip boundaries follow the camera's keyframes
        due = config.CCTV_VIDEO_EVERY_S > 0 and (self._last_video is None or now - self._last_video >= config.CCTV_VIDEO_EVERY_S - config.CCTV_SEGMENT_S / 2)
        use_video = due and pending["video"] == 0
        use_audio = bool(ffprobe(path).get("has_audio"))
        if not use_video and not use_audio:  # camera without microphone, video not due
            path.unlink(missing_ok=True)
            return None
        if use_video:
            self._last_video = now
        captured = datetime.strptime(m.group(1), "%Y%m%d_%H%M%S").astimezone(timezone.utc)
        job_id = uuid.uuid4().hex
        up = config.UPLOADS_DIR / job_id
        up.mkdir(parents=True)
        dst = up / "video.mp4"  # one file serves both inputs
        shutil.move(str(path), dst)
        db.create_job(job_id, video_name=path.name if use_video else None, video_path=str(dst) if use_video else None,
                      audio_name=path.name if use_audio else None, audio_path=str(dst) if use_audio else None,
                      source="cctv", captured_at=captured.isoformat(timespec="seconds"))
        jobs.enqueue(job_id)
        return job_id


def _delete_job(job_id):
    shutil.rmtree(config.JOBS_DIR / job_id, ignore_errors=True)
    shutil.rmtree(config.UPLOADS_DIR / job_id, ignore_errors=True)
    db.delete_job(job_id)


def _size(job_id):
    return sum(f.stat().st_size for base in (config.UPLOADS_DIR, config.JOBS_DIR)
               for f in (base / job_id).glob("*") if f.is_file())


def prune():
    """Delete old CCTV jobs (age, total size, free disk). Uploads and clips that raised an alert are never touched."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=config.CCTV_RETENTION_HOURS)
    rows = [j for j in db.finished_jobs("cctv") if j["alert_status"] not in KEEP_ALERTS]  # oldest first
    sizes = {j["id"]: _size(j["id"]) for j in rows}
    total = sum(sizes.values())
    free = shutil.disk_usage(config.UPLOADS_DIR).free
    removed = 0
    for j in rows:
        old = datetime.fromisoformat(j["created_at"]) < cutoff
        if not (old or total > config.CCTV_MAX_GB * 1e9 or free < config.CCTV_MIN_FREE_GB * 1e9):
            break
        _delete_job(j["id"])
        total -= sizes[j["id"]]
        free += sizes[j["id"]]
        removed += 1
    # clips left behind by a crash; anything newer may still be written to
    for f in recordings_dir().glob("seg_*.mp4"):
        try:
            if SEG_RE.match(f.name) and time.time() - f.stat().st_mtime > 3600:
                f.unlink()
        except OSError:
            pass
    if removed:
        log.info("retention: removed %d old CCTV job(s)", removed)
    return removed


recorder = Recorder()


def status():
    """Technical status (advanced page). The farmer pages use farm_service.summary()."""
    return dict(
        configured=configured(), state=recorder.state, running=recorder.running, last_error=recorder.last_error,
        live_error=live_service.view.error, live=live_service.view.counts(), started_at=recorder.started_at,
        last_clip_at=recorder.last_clip_at, clips=recorder.clips, skipped=recorder.skipped,
        reconnects=recorder.reconnects, pending=db.pending_jobs("cctv"),
        settings=dict(segment_s=config.CCTV_SEGMENT_S, video_every_s=config.CCTV_VIDEO_EVERY_S,
                      retention_hours=config.CCTV_RETENTION_HOURS, max_gb=config.CCTV_MAX_GB))


def shutdown():
    recorder.stop()
