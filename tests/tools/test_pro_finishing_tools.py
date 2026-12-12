"""finishing_pass, beat_detect, speech_denoise and the procedural looks."""

from __future__ import annotations

import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.looks import LOOKS, ensure_lut, render_cube  # noqa: E402
from tools.analysis.beat_detect import BeatDetect, build_cut_points  # noqa: E402
from tools.audio.speech_denoise import SpeechDenoise  # noqa: E402
from tools.enhancement.finishing_pass import FinishingPass  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe not installed")


# ----------------------------------------------------------------------------- looks


@pytest.mark.parametrize("name", sorted(LOOKS))
def test_look_keeps_black_and_white_anchored_and_in_range(name):
    fn, _ = LOOKS[name]
    out = np.clip(fn(np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0], [0.5, 0.5, 0.5]])), 0, 1)
    assert out[0].max() < 0.08, "blacks should stay near black"
    assert out[1].min() > 0.9, "whites should stay near white"
    assert abs(out[2].mean() - 0.5) < 0.06, "mid grey should stay roughly mid grey"


def test_render_cube_layout():
    text = render_cube("teal_orange", size=5)
    rows = [line for line in text.splitlines() if line and line[0].isdigit()]
    assert "LUT_3D_SIZE 5" in text
    assert len(rows) == 125
    assert rows[0].split() and all(0.0 <= float(v) <= 1.0 for v in rows[-1].split())


def test_ensure_lut_rejects_unknown_look(tmp_path):
    with pytest.raises(KeyError):
        ensure_lut("not_a_look", tmp_path)


# ------------------------------------------------------------------- finishing_pass


def test_finishing_filter_order_lut_before_grain():
    vf = FinishingPass().build_video_filter({"finish": "film"}, Path("/tmp/x.cube"))
    assert vf.index("lut3d") < vf.index("noise=")
    assert vf.endswith("format=yuv420p")


def test_finishing_filter_none_is_passthrough():
    assert FinishingPass().build_video_filter({"finish": "none"}, None) == "format=yuv420p"


@pytest.fixture
def quiet_clip(tmp_path):
    p = tmp_path / "in.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:d=3:r=25",
         "-f", "lavfi", "-i", "sine=f=440:d=3", "-filter:a", "volume=0.05",
         "-c:v", "libx264", "-c:a", "aac", "-shortest", str(p)],
        check=True,
    )
    return p


@needs_ffmpeg
def test_finishing_pass_hits_platform_loudness(quiet_clip, tmp_path):
    out = tmp_path / "master.mp4"
    r = FinishingPass().execute({
        "input_path": str(quiet_clip), "output_path": str(out),
        "platform": "youtube", "look": "warm_film", "finish": "subtle", "preset": "ultrafast",
    })
    assert r.success, r.error
    assert out.exists()
    assert abs(r.data["loudness_after"]["integrated_lufs"] - (-14.0)) < 1.0
    assert r.data["loudness_after"]["true_peak_dbtp"] <= -0.5


@needs_ffmpeg
def test_finishing_pass_refuses_in_place(quiet_clip):
    r = FinishingPass().execute({"input_path": str(quiet_clip), "output_path": str(quiet_clip)})
    assert not r.success


# ---------------------------------------------------------------------- beat_detect


def _write_drum_loop(path: Path, bpm: float = 128, seconds: float = 16, sr: int = 44100) -> np.ndarray:
    rng = np.random.default_rng(0)
    per = 60.0 / bpm
    y = np.zeros(int(sr * seconds))
    n = int(0.25 * sr)
    t = np.arange(n) / sr
    kick = np.sin(2 * np.pi * np.cumsum(50 + 100 * np.exp(-t / 0.03)) / sr) * np.exp(-t / 0.08)
    kick[: int(0.003 * sr)] += rng.normal(0, 0.6, int(0.003 * sr))
    beats = np.arange(0.5, seconds - 0.3, per)
    for i, b in enumerate(beats):
        s = int(b * sr)
        y[s:s + n] += kick * (1.0 if i % 4 == 0 else 0.8)
        h = int((b + per / 2) * sr)
        hl = int(0.03 * sr)
        y[h:h + hl] += rng.normal(0, 0.12, hl) * np.exp(-np.arange(hl) / (0.005 * sr))
    y = (y / np.abs(y).max() * 0.8 * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(y.tobytes())
    return beats


@needs_ffmpeg
def test_beat_detect_finds_tempo_and_grid(tmp_path):
    wav = tmp_path / "loop.wav"
    truth = _write_drum_loop(wav)
    r = BeatDetect().execute({"input_path": str(wav), "backend": "numpy", "rhythm": "bar",
                              "output_path": str(tmp_path / "beats.json")})
    assert r.success, r.error
    assert abs(r.data["bpm"] - 128) < 2
    errs = [np.min(np.abs(truth - b)) for b in r.data["beats"]]
    assert max(errs) < 0.06, "every beat should land within ~1.5 frames of a real hit"
    assert abs(r.data["downbeats"][0] - 0.5) < 0.06, "bar should start on the accented kick"
    assert (tmp_path / "beats.json").exists()


def test_cut_points_respect_min_shot():
    beats = [i * 0.25 for i in range(17)]
    cuts = build_cut_points(beats, beats[::4], "beat", 0.6, 4)
    assert all(b - a >= 0.6 - 1e-9 for a, b in zip(cuts, cuts[1:]))
    assert build_cut_points(beats, beats[::4], "bar", 0, 4) == beats[::4]


# -------------------------------------------------------------------- speech_denoise


@needs_ffmpeg
def test_speech_denoise_ffmpeg_engine_keeps_video(tmp_path):
    src = tmp_path / "noisy.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x120:d=2",
         "-f", "lavfi", "-i", "anoisesrc=d=2:a=0.05", "-shortest", "-c:v", "libx264", "-c:a", "aac", str(src)],
        check=True,
    )
    out = tmp_path / "clean.mp4"
    r = SpeechDenoise().execute({"input_path": str(src), "output_path": str(out), "engine": "ffmpeg"})
    assert r.success, r.error
    streams = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    assert "video" in streams and "audio" in streams
