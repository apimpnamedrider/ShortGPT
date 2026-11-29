import asyncio
import hmac
import math
import random
import wave
from array import array
import json
import os
import re
import shutil
import subprocess
import time
import threading
import selectors
import tempfile
import uuid
from pathlib import Path

from urllib.parse import quote

from shortGPT.config.languages import EDGE_TTS_VOICENAME_MAPPING, Language


VIDEO_DIR = Path(os.environ.get("VIDEO_OUTPUT_DIR", "/app/videos"))
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
]


def _run(command, timeout=900):
    """Run a media command while streaming output and render progress into job state."""
    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1, errors="replace"
    )
    output = []
    deadline = time.monotonic() + timeout
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    try:
        while True:
            if time.monotonic() >= deadline:
                process.kill()
                process.wait()
                raise RuntimeError(f"Render command timed out after {timeout} seconds.")
            events = selector.select(timeout=1.0)
            if events:
                line = process.stdout.readline()
                if not line and process.poll() is not None:
                    break
                if line:
                    output.append(line)
                    if len(output) > 3000:
                        output = output[-2000:]
                    match = re.search(r"SHORTSFORGE_PROGRESS\s+(\d+)\s+(\d+)", line)
                    job_id = getattr(_JOB_CONTEXT, "job_id", None)
                    if match and job_id:
                        current, total = int(match.group(1)), max(1, int(match.group(2)))
                        with _RENDER_JOBS_LOCK:
                            job = _RENDER_JOBS.get(job_id)
                            if job:
                                job["progress"] = min(85, 10 + int(75 * current / total))
                                job["stage"] = f"Rendering 3D frames ({current}/{total})"
                                job["updatedAt"] = time.time()
                    elif line.strip():
                        print(line.rstrip()[-1200:], flush=True)
            elif process.poll() is not None:
                # Drain any final buffered output before exiting.
                remainder = process.stdout.read()
                if remainder:
                    output.append(remainder)
                break
        return_code = process.wait()
    finally:
        selector.close()
        if process.stdout:
            process.stdout.close()
    combined = "".join(output)
    if return_code != 0:
        detail = combined.strip() or "No media diagnostic output"
        print(f"Render command failed (exit {return_code}): {detail[-6000:]}", flush=True)
        raise RuntimeError(f"Render command failed: {detail[-1200:]}")
    return combined.strip()


def _validate_mp4(path):
    if not path.is_file() or path.stat().st_size < 10_000:
        raise RuntimeError("The renderer did not create a usable MP4 file.")
    probe = _run([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height",
        "-of", "default=noprint_wrappers=1", str(path),
    ], timeout=30)
    if "codec_name=h264" not in probe or "width=1080" not in probe or "height=1920" not in probe:
        raise RuntimeError("The rendered file is not a valid 1080x1920 H.264 vertical MP4.")
    if "codec_type=audio" not in probe:
        raise RuntimeError("The final MP4 has no narration/audio track.")
    duration = float(_run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], timeout=30))
    if duration < 59.5 or duration > 60.5:
        raise RuntimeError(
            "The final MP4 must be exactly 60 seconds; the validated file is {:.2f} seconds.".format(duration)
        )
    return {"duration": round(duration, 2), "bytes": path.stat().st_size, "probe": probe}


def _cleanup_old_outputs():
    """Recover volume space without touching the newest preview videos."""
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    now = time.time()
    entries = list(VIDEO_DIR.iterdir())
    # Render jobs are serialized, so old work folders are always safe to remove.
    for item in entries:
        try:
            if item.is_dir() and item.name.startswith("job-"):
                # The render semaphore guarantees no other job is actively writing here.
                shutil.rmtree(item, ignore_errors=True)
            elif item.is_file() and item.suffix.lower() == ".mp4" and now - item.stat().st_mtime > 30 * 24 * 60 * 60:
                item.unlink(missing_ok=True)
        except OSError as exc:
            print(f"Output cleanup skipped for {item.name}: {exc}")

    usage = shutil.disk_usage(VIDEO_DIR)
    if usage.free < 180 * 1024 * 1024:
        completed = sorted(
            (p for p in VIDEO_DIR.glob("shorts-forge-*.mp4") if p.is_file()),
            key=lambda p: p.stat().st_mtime,
        )
        # Retain the newest completed preview; older confirmed downloads can be removed when space is tight.
        while usage.free < 220 * 1024 * 1024 and len(completed) > 1:
            oldest = completed.pop(0)
            try:
                oldest.unlink(missing_ok=True)
                print(f"Removed old preview to recover render storage: {oldest.name}", flush=True)
            except OSError as exc:
                print(f"Could not remove old preview {oldest.name}: {exc}", flush=True)
            usage = shutil.disk_usage(VIDEO_DIR)

    if usage.free < 120 * 1024 * 1024:
        raise RuntimeError(
            f"Not enough render storage: only {usage.free // (1024 * 1024)} MB free. "
            "Download and remove older videos or increase the Railway volume."
        )


def _voice_candidates(language, preferred_voice):
    candidates = [preferred_voice]
    try:
        selected = Language(language)
        mapping = EDGE_TTS_VOICENAME_MAPPING.get(selected, {})
        candidates.extend([mapping.get("female"), mapping.get("male")])
    except Exception:
        pass
    # Use separate regional voices as fallbacks for the common English selection.
    if str(language).lower() == "english":
        candidates.extend([
            "en-ZA-LukeNeural",
            "en-ZA-LeahNeural",
            "en-AU-WilliamNeural",
            "en-US-GuyNeural",
            "en-GB-RyanNeural",
        ])
    unique = []
    for item in candidates:
        if item and item not in unique:
            unique.append(item)
    return unique



async def _make_voice(text, voice, audio_path, language="English"):
    """Generate narration with the original free Edge TTS neural voices."""
    import edge_tts

    candidates = _voice_candidates(language, voice)
    if not candidates:
        candidates = ["en-AU-WilliamNeural"]
    errors = []
    for candidate in candidates:
        try:
            audio_path.unlink(missing_ok=True)
            communicate = edge_tts.Communicate(text, candidate)
            await communicate.save(str(audio_path))
            if audio_path.is_file() and audio_path.stat().st_size > 1000:
                print("Narration generated with Edge TTS voice " + candidate + ".", flush=True)
                return candidate
            errors.append(candidate + ": Edge TTS returned an empty audio file")
        except Exception as exc:
            errors.append(candidate + ": " + str(exc)[:240])
            audio_path.unlink(missing_ok=True)
    raise RuntimeError("Edge TTS narration failed for all available voices: " + " | ".join(errors[-5:]))

def _make_sfx_track(scenes, audio_path):
    """Create subtle, scene-matched sound effects locally without paid audio APIs."""
    sample_rate = 22050
    frames_per_scene = sample_rate * 6
    with wave.open(str(audio_path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        for scene_index, scene in enumerate(scenes):
            description = str(scene.get("sfx") or "").lower()
            rng = random.Random(scene_index + 17)
            samples = array("h")
            previous_noise = 0.0
            for frame in range(frames_per_scene):
                t = frame / sample_rate
                fade = min(1.0, t * 5.0, (6.0 - t) * 5.0)
                value = 0.0
                if any(word in description for word in ["heartbeat", "pulse"]):
                    for beat_time in (0.35, 0.62, 1.35, 1.62, 2.35, 2.62, 3.35, 3.62, 4.35, 4.62, 5.35, 5.62):
                        pulse = math.exp(-((t - beat_time) / 0.075) ** 2)
                        value += 0.30 * pulse * math.sin(2 * math.pi * 58 * (t - beat_time))
                elif any(word in description for word in ["click", "metal", "assembly", "mechanical", "engagement"]):
                    for click_time in (0.45, 1.25, 2.05, 2.85, 3.65, 4.45, 5.25):
                        click = math.exp(-max(0.0, t - click_time) * 28.0) if t >= click_time else 0.0
                        value += 0.16 * click * math.sin(2 * math.pi * 920 * (t - click_time))
                elif any(word in description for word in ["water", "liquid", "rain", "river", "flow"]):
                    noise = rng.uniform(-1.0, 1.0)
                    previous_noise = previous_noise * 0.88 + noise * 0.12
                    value = previous_noise * (0.16 + 0.05 * math.sin(2 * math.pi * 0.35 * t))
                elif any(word in description for word in ["whoosh", "sweep", "air", "wind", "vapor"]):
                    noise = rng.uniform(-1.0, 1.0)
                    envelope = math.sin(math.pi * t / 6.0) ** 1.5
                    previous_noise = previous_noise * 0.72 + noise * 0.28
                    value = previous_noise * 0.20 * envelope
                elif any(word in description for word in ["rumble", "hum", "rotating", "engine", "solar"]):
                    value = 0.12 * math.sin(2 * math.pi * 58 * t) + 0.045 * math.sin(2 * math.pi * 116 * t)
                    value *= 0.75 + 0.25 * math.sin(2 * math.pi * 0.22 * t)
                else:
                    noise = rng.uniform(-1.0, 1.0)
                    previous_noise = previous_noise * 0.92 + noise * 0.08
                    value = 0.055 * previous_noise + 0.025 * math.sin(2 * math.pi * 180 * t)
                sample = max(-0.32, min(0.32, value * fade))
                samples.append(int(sample * 32767))
            output.writeframes(samples.tobytes())


def _parse_scene_time(value, fallback_start, fallback_end):
    """Accept ranges such as 0-12s, 12–24s, or a plain duration."""
    raw = str(value or "")
    nums = re.findall(r"\d+(?:\.\d+)?", raw)
    if len(nums) >= 2:
        start, end = float(nums[0]), float(nums[1])
    elif len(nums) == 1:
        start, end = fallback_start, float(nums[0])
    else:
        start, end = fallback_start, fallback_end
    start = max(0.0, min(59.0, start))
    end = max(start + 1.0, min(60.0, end))
    return start, end


_RENDER_JOBS = {}
_RENDER_JOBS_LOCK = threading.Lock()
_JOB_CONTEXT = threading.local()
_RENDER_SEMAPHORE = threading.Semaphore(1)


def _set_job_stage(stage, progress):
    job_id = getattr(_JOB_CONTEXT, "job_id", None)
    if not job_id:
        return
    with _RENDER_JOBS_LOCK:
        job = _RENDER_JOBS.get(job_id)
        if job:
            job.update({"stage": stage, "progress": max(job.get("progress", 0), progress),
                        "updatedAt": time.time()})


def start_render_job(topic, language, token, storyboard_json):
    """Queue a render on a daemon thread and return immediately."""
    job_id = uuid.uuid4().hex
    with _RENDER_JOBS_LOCK:
        _RENDER_JOBS[job_id] = {
            "status": "queued", "progress": 0, "stage": "Queued",
            "videoUrl": None, "error": None, "createdAt": time.time(),
            "updatedAt": time.time()
        }

    def run():
        _JOB_CONTEXT.job_id = job_id
        try:
            with _RENDER_JOBS_LOCK:
                waiting = sum(1 for item in _RENDER_JOBS.values() if item.get("status") == "queued")
                _RENDER_JOBS[job_id].update({"status": "queued", "stage": "Waiting for render slot (queue position approx. %d)" % max(1, waiting),
                                             "progress": 1, "updatedAt": time.time()})
            # Serialize provider jobs so the worker does not overload memory or temporary storage.
            with _RENDER_SEMAPHORE:
                with _RENDER_JOBS_LOCK:
                    _RENDER_JOBS[job_id].update({"status": "rendering", "stage": "Preparing storyboard",
                                                 "progress": 3, "updatedAt": time.time()})
                video_url = render_video(topic, language, token, storyboard_json)
            with _RENDER_JOBS_LOCK:
                _RENDER_JOBS[job_id].update({
                    "status": "completed", "progress": 100, "stage": "Complete",
                    "videoUrl": video_url, "updatedAt": time.time()
                })
        except Exception as exc:
            print(f"Render job {job_id} failed: {type(exc).__name__}: {exc}", flush=True)
            with _RENDER_JOBS_LOCK:
                _RENDER_JOBS[job_id].update({
                    "status": "failed", "stage": "Failed",
                    "error": str(exc)[:1000], "updatedAt": time.time()
                })
        finally:
            try:
                del _JOB_CONTEXT.job_id
            except AttributeError:
                pass

    thread = threading.Thread(target=run, name=f"render-{job_id[:8]}", daemon=True)
    thread.start()
    return job_id


def get_render_job(job_id):
    with _RENDER_JOBS_LOCK:
        job = _RENDER_JOBS.get(job_id)
        return dict(job) if job else None




def render_video(topic: str, language: str, token: str, storyboard_json: str = "") -> str:
    """Render a 60-second topic-aware procedural CGI Short locally, without paid generation APIs."""
    expected_token = os.environ.get("SHORTGPT_API_TOKEN", "")
    if not expected_token or not hmac.compare_digest(str(token or ""), expected_token):
        raise ValueError("Invalid worker token.")
    topic = (topic or "").strip()
    if not topic or len(topic) > 600:
        raise ValueError("Enter a topic between 1 and 600 characters.")
    if not storyboard_json:
        raise ValueError("A scene-by-scene storyboard is required. Generate a script before rendering.")
    try:
        storyboard = json.loads(storyboard_json)
    except (TypeError, ValueError):
        raise ValueError("The scene storyboard is not valid JSON.")
    scenes = storyboard.get("scenes") if isinstance(storyboard, dict) else None
    if not isinstance(scenes, list) or len(scenes) != 10:
        raise ValueError("Generate exactly ten narration-matched scenes before rendering.")

    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    _cleanup_old_outputs()
    output_path = VIDEO_DIR / ("shorts-forge-" + uuid.uuid4().hex + ".mp4")
    work_dir = Path(tempfile.mkdtemp(prefix="shortsforge-cgi-"))
    silent_path = work_dir / "topic-cgi-silent.mp4"
    audio_path = work_dir / "narration.mp3"
    sfx_path = work_dir / "scene-sound-effects.wav"
    storyboard_path = work_dir / "storyboard.json"
    temporary_final = work_dir / "finished.tmp.mp4"
    # The render work directory is under /tmp while VIDEO_DIR is usually a
    # mounted Railway volume. A rename across those filesystems raises EXDEV.
    # Copy into a staging file on the destination filesystem, validate it,
    # then atomically rename within VIDEO_DIR.
    destination_staging = VIDEO_DIR / (output_path.name + ".part")
    try:
        storyboard_path.write_text(json.dumps(storyboard, ensure_ascii=False), encoding="utf-8")
        narration = " ".join(str(scene.get("voice") or scene.get("narration") or "").strip()
                             for scene in scenes).strip()
        if not narration:
            raise ValueError("The storyboard has no narration text.")
        _set_job_stage("Generating Edge neural narration", 5)
        asyncio.run(_make_voice(narration, "", audio_path, language))
        _make_sfx_track(scenes, sfx_path)

        _set_job_stage("Building topic-specific animated CGI", 8)
        renderer = Path(__file__).with_name("topic_cgi_render.py")
        if not renderer.is_file():
            raise RuntimeError("The topic-aware CGI renderer is missing from the worker image.")
        blender = shutil.which("blender")
        if not blender:
            raise RuntimeError("Blender is not installed. The worker image must include Blender.")
        _run([
            blender, "--background", "--threads", "1", "--python", str(renderer), "--",
            "--topic", topic, "--storyboard", str(storyboard_path),
            "--output", str(silent_path), "--fps", "12", "--seconds", "60",
            "--width", "540", "--height", "960"
        ], timeout=7200)
        if not silent_path.is_file() or silent_path.stat().st_size < 10000:
            raise RuntimeError("Blender did not produce a valid silent CGI video.")

        _set_job_stage("Assembling narration and final MP4", 88)
        _run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(silent_path), "-i", str(audio_path), "-i", str(sfx_path),
            "-filter_complex", "[1:a]volume=1.0[narration];[2:a]volume=0.16[sfx];[narration][sfx]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-vf", "scale=1080:1920:flags=lanczos,fps=24,format=yuv420p",
            "-t", "60", "-r", "24", "-c:v", "libx264", "-preset", "ultrafast",
            "-crf", "25", "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
            "-movflags", "+faststart", str(temporary_final)
        ], timeout=1800)
        if not temporary_final.is_file():
            raise RuntimeError("FFmpeg did not create the completed MP4.")
        _validate_mp4(temporary_final)
        with temporary_final.open("rb") as source, destination_staging.open("wb") as destination:
            shutil.copyfileobj(source, destination, length=1024 * 1024)
            destination.flush()
            os.fsync(destination.fileno())
        _validate_mp4(destination_staging)
        # Both paths now live on VIDEO_DIR's filesystem, so this rename is atomic.
        os.replace(str(destination_staging), str(output_path))
        _validate_mp4(output_path)
        public_domain = os.environ.get("RAILWAY_PUBLIC_DOMAIN", "")
        if not public_domain:
            raise RuntimeError("Railway public domain is not configured.")
        return "https://" + public_domain + "/gradio_api/file=" + quote(str(output_path), safe="/")
    except Exception:
        output_path.unlink(missing_ok=True)
        destination_staging.unlink(missing_ok=True)
        temporary_final.unlink(missing_ok=True)
        raise
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)

