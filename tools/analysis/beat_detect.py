"""Beat, downbeat and onset detection for music-synced editing.

Cutting on the beat is the single biggest "feels professional" upgrade for
montages, reels, trailers and music videos. This tool turns a music track (or
any video with music) into a timing map an edit can snap to:

* ``bpm`` and ``beats`` — beat grid (seconds)
* ``downbeats`` — bar starts (assumes 4/4 unless ``beats_per_bar`` is given)
* ``onsets`` — transient hits (drums, stabs) for accent cuts / flashes / SFX
* ``cut_points`` — a ready-made cut list at the requested rhythm
  (``beat``, ``half_bar``, ``bar``, ``two_bars``) honoring ``min_shot_seconds``

Backends: ``librosa`` when installed (more robust tempo estimation), otherwise
a dependency-free NumPy implementation (spectral-flux onset envelope +
autocorrelation tempo + Ellis dynamic-programming beat tracker). Audio is
decoded with FFmpeg, so any container works.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

import numpy as np

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    ToolResult,
    ToolStability,
    ToolTier,
)

SR = 22050
HOP = 512
N_FFT = 2048
RHYTHMS = {"beat": 1, "half_bar": 2, "bar": 4, "two_bars": 8}


def decode_mono(path: Path, sr: int = SR, start: float = 0.0, duration: float | None = None) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if start:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(path)]
    if duration:
        cmd += ["-t", str(duration)]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace")[-400:] or "ffmpeg decode failed")
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def _band_matrix(n_bins: int, sr: int, n_fft: int, n_bands: int = 40, fmin: float = 30.0,
                 fmax: float = 11000.0) -> np.ndarray:
    """Triangular log-spaced filterbank (mel-like) so kicks weigh as much as hats."""
    freqs = np.linspace(0, sr / 2, n_bins)
    edges = np.geomspace(fmin, min(fmax, sr / 2), n_bands + 2)
    fb = np.zeros((n_bands, n_bins))
    for i in range(n_bands):
        lo, mid, hi = edges[i], edges[i + 1], edges[i + 2]
        up = (freqs - lo) / (mid - lo)
        down = (hi - freqs) / (hi - mid)
        fb[i] = np.clip(np.minimum(up, down), 0, None)
        if fb[i].sum() == 0:  # band narrower than an FFT bin
            fb[i, int(np.argmin(np.abs(freqs - mid)))] = 1.0
    return fb / fb.sum(axis=1, keepdims=True)


def onset_envelope(y: np.ndarray, sr: int = SR, hop: int = HOP, n_fft: int = N_FFT) -> np.ndarray:
    """Log-band spectral flux onset strength; frame t is centered at t * hop / sr."""
    y = np.pad(y, (n_fft // 2, n_fft // 2))
    if len(y) < n_fft:
        y = np.pad(y, (0, n_fft - len(y)))
    n_frames = 1 + (len(y) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n_frames)[:, None]
    frames = y[idx] * np.hanning(n_fft)[None, :]
    mag = np.abs(np.fft.rfft(frames, axis=1))
    bands = mag @ _band_matrix(mag.shape[1], sr, n_fft).T
    logband = np.log1p(1000.0 * bands)
    flux = np.maximum(0.0, np.diff(logband, axis=0)).mean(axis=1)
    flux = np.concatenate([[0.0], flux])
    # remove slow trend so quiet and loud sections are comparable
    win = max(1, int(round(sr / hop)))  # ~1 s
    trend = np.convolve(flux, np.ones(win) / win, mode="same")
    env = np.maximum(0.0, flux - trend)
    peak = env.max()
    return env / peak if peak > 0 else env


def estimate_tempo(env: np.ndarray, fps: float, bpm_min: float = 60, bpm_max: float = 200,
                   prior_bpm: float = 120) -> float:
    env = env - env.mean()
    ac = np.correlate(env, env, mode="full")[len(env) - 1:]
    lags = np.arange(len(ac))
    lo = int(np.floor(60 * fps / bpm_max))
    hi = min(len(ac) - 1, int(np.ceil(60 * fps / bpm_min)))
    if hi <= lo:
        return prior_bpm
    cand = lags[lo:hi + 1]
    bpms = 60.0 * fps / np.maximum(cand, 1)
    weight = np.exp(-0.5 * (np.log2(bpms / prior_bpm) / 1.0) ** 2)
    score = ac[lo:hi + 1] * weight
    best = cand[int(np.argmax(score))]
    # parabolic refinement
    if lo < best < hi:
        a, b, c = ac[best - 1], ac[best], ac[best + 1]
        denom = a - 2 * b + c
        shift = 0.5 * (a - c) / denom if denom != 0 else 0.0
        best = best + float(np.clip(shift, -0.5, 0.5))
    return float(60.0 * fps / best)


def track_beats(env: np.ndarray, fps: float, bpm: float, tightness: float = 100.0) -> np.ndarray:
    """Ellis (2007) dynamic-programming beat tracker. Returns frame indices."""
    period = 60.0 * fps / bpm
    n = len(env)
    if n == 0 or period <= 0:
        return np.array([], dtype=int)
    local = np.convolve(env, np.exp(-0.5 * (np.arange(-period, period + 1) * 32.0 / period) ** 2), "same")
    score = local.copy()
    backlink = -np.ones(n, dtype=int)
    window = np.arange(-int(round(2 * period)), -int(round(period / 2)) + 1)
    txcost = -tightness * np.log(-window / period) ** 2
    for t in range(n):
        cand = t + window
        valid = cand >= 0
        if not valid.any():
            continue
        vals = txcost[valid] + score[cand[valid]]
        k = int(np.argmax(vals))
        score[t] = local[t] + vals[k]
        backlink[t] = cand[valid][k]
    # pick the last beat among strong-scoring frames near the end
    tail = score[max(0, n - int(round(period))):]
    t = max(0, n - len(tail)) + int(np.argmax(tail))
    beats = [t]
    while backlink[t] >= 0:
        t = backlink[t]
        beats.append(t)
    beats = np.array(beats[::-1])
    # trim weak leading/trailing beats (silence/fades)
    strength = local[beats]
    thresh = 0.5 * np.median(strength) if len(strength) else 0
    keep = np.where(strength >= thresh)[0]
    if len(keep):
        beats = beats[keep[0]:keep[-1] + 1]
    return beats


def pick_onsets(env: np.ndarray, fps: float, delta: float = 0.07, min_gap_s: float = 0.1) -> np.ndarray:
    w = max(1, int(round(0.1 * fps)))
    padded = np.pad(env, w, mode="edge")
    local_max = np.array([padded[i:i + 2 * w + 1].max() for i in range(len(env))])
    mean = np.convolve(env, np.ones(2 * w + 1) / (2 * w + 1), "same")
    peaks = np.where((env == local_max) & (env >= mean + delta))[0]
    out: list[int] = []
    gap = min_gap_s * fps
    for p in peaks:
        if not out or p - out[-1] >= gap:
            out.append(int(p))
    return np.array(out, dtype=int)


def low_band_energy(y: np.ndarray, sr: int = SR, hop: int = HOP, n_fft: int = N_FFT,
                    cutoff_hz: float = 200.0) -> np.ndarray:
    """Linear (not log) bass energy per frame; kicks/bass notes mark bar starts."""
    y = np.pad(y, (n_fft // 2, n_fft // 2))
    n_frames = 1 + (len(y) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n_frames)[:, None]
    mag = np.abs(np.fft.rfft(y[idx] * np.hanning(n_fft)[None, :], axis=1))
    top = max(1, int(cutoff_hz * n_fft / sr))
    return (mag[:, :top] ** 2).sum(axis=1)


def choose_downbeat_phase(beat_frames: np.ndarray, accent: np.ndarray, beats_per_bar: int) -> int:
    """Pick the beat phase whose beats carry the most accent (bass energy)."""
    if len(beat_frames) < beats_per_bar * 2:
        return 0
    w = 2  # frames either side of the beat
    s = np.array([accent[max(0, f - w): f + w + 1].max() for f in beat_frames])
    return int(np.argmax([s[k::beats_per_bar].mean() for k in range(beats_per_bar)]))


def build_cut_points(beats: list[float], downbeats: list[float], rhythm: str,
                     min_shot_seconds: float, beats_per_bar: int) -> list[float]:
    stride = {"beat": 1, "half_bar": max(1, beats_per_bar // 2), "bar": beats_per_bar,
              "two_bars": 2 * beats_per_bar}[rhythm]
    if rhythm == "beat" or not downbeats:
        grid = beats[::stride]
    else:
        first = beats.index(downbeats[0]) if downbeats[0] in beats else 0
        grid = beats[first::stride]
    cuts: list[float] = []
    for t in grid:
        if not cuts or t - cuts[-1] >= min_shot_seconds - 1e-6:
            cuts.append(t)
    return cuts


class BeatDetect(BaseTool):
    name = "beat_detect"
    version = "0.1.0"
    tier = ToolTier.CORE
    capability = "analysis"
    provider = "ffmpeg"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC

    dependencies = ["cmd:ffmpeg"]
    install_instructions = (
        "Install FFmpeg. Optional: `pip install librosa` for more robust tempo estimation."
    )
    agent_skills = ["ffmpeg"]

    capabilities = ["beat_tracking", "tempo_estimation", "downbeats", "onset_detection", "cut_points"]

    input_schema = {
        "type": "object",
        "required": ["input_path"],
        "properties": {
            "input_path": {"type": "string", "description": "Music file or video with music"},
            "output_path": {"type": "string", "description": "Optional JSON file to write the timing map to"},
            "rhythm": {"type": "string", "enum": list(RHYTHMS.keys()), "default": "beat"},
            "min_shot_seconds": {"type": "number", "default": 0.4},
            "beats_per_bar": {"type": "integer", "default": 4},
            "bpm_hint": {"type": "number", "description": "Expected tempo; biases the estimate"},
            "start_seconds": {"type": "number", "default": 0},
            "duration_seconds": {"type": "number"},
            "backend": {"type": "string", "enum": ["auto", "numpy", "librosa"], "default": "auto"},
        },
    }

    resource_profile = ResourceProfile(cpu_cores=1, ram_mb=1024, vram_mb=0, disk_mb=10)
    idempotency_key_fields = [
        "input_path", "rhythm", "min_shot_seconds", "beats_per_bar", "bpm_hint",
        "start_seconds", "duration_seconds", "backend",
    ]
    side_effects = ["optionally writes a JSON timing map to output_path"]
    user_visible_verification = [
        "Play the cut list against the music: cuts should land on the kick/snare, not between",
        "If the BPM looks halved or doubled, re-run with bpm_hint",
    ]

    def _analyze_numpy(self, y: np.ndarray, bpm_hint: float | None) -> tuple[float, np.ndarray, np.ndarray]:
        fps = SR / HOP
        env = onset_envelope(y)
        bpm = estimate_tempo(env, fps, prior_bpm=bpm_hint or 120)
        beats = track_beats(env, fps, bpm)
        return bpm, beats, env

    def _analyze_librosa(self, y: np.ndarray, bpm_hint: float | None) -> tuple[float, np.ndarray, np.ndarray]:
        import librosa  # type: ignore

        env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP)
        tempo, beats = librosa.beat.beat_track(
            onset_envelope=env, sr=SR, hop_length=HOP, start_bpm=bpm_hint or 120, units="frames"
        )
        env = env / env.max() if env.max() > 0 else env
        return float(np.atleast_1d(tempo)[0]), np.asarray(beats, dtype=int), env

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        path = Path(inputs["input_path"])
        if not path.exists():
            return ToolResult(success=False, error=f"Input not found: {path}")
        rhythm = inputs.get("rhythm", "beat")
        if rhythm not in RHYTHMS:
            return ToolResult(success=False, error=f"Unknown rhythm: {rhythm}")
        bpb = int(inputs.get("beats_per_bar", 4))
        offset = float(inputs.get("start_seconds", 0) or 0)
        start = time.time()

        try:
            y = decode_mono(path, start=offset, duration=inputs.get("duration_seconds"))
        except RuntimeError as exc:
            return ToolResult(success=False, error=f"Audio decode failed: {exc}")
        if len(y) < SR:
            return ToolResult(success=False, error="Audio shorter than 1 second or no audio stream")

        backend = inputs.get("backend", "auto")
        used = "numpy"
        if backend in ("auto", "librosa"):
            try:
                bpm, beat_frames, env = self._analyze_librosa(y, inputs.get("bpm_hint"))
                used = "librosa"
            except ImportError:
                if backend == "librosa":
                    return ToolResult(success=False, error="librosa not installed: pip install librosa")
                bpm, beat_frames, env = self._analyze_numpy(y, inputs.get("bpm_hint"))
        else:
            bpm, beat_frames, env = self._analyze_numpy(y, inputs.get("bpm_hint"))

        fps = SR / HOP
        to_s = lambda frames: [round(offset + float(f) / fps, 3) for f in frames]  # noqa: E731
        beats = to_s(beat_frames)
        phase = choose_downbeat_phase(beat_frames, low_band_energy(y), bpb)
        downbeats = beats[phase::bpb]
        onset_frames = pick_onsets(env, fps)
        onsets = to_s(onset_frames)
        cuts = build_cut_points(beats, downbeats, rhythm, float(inputs.get("min_shot_seconds", 0.4)), bpb)

        data = {
            "input": str(path),
            "backend": used,
            "bpm": round(bpm, 2),
            "beat_interval_seconds": round(60.0 / bpm, 4) if bpm else None,
            "beats_per_bar": bpb,
            "beats": beats,
            "downbeats": downbeats,
            "onsets": onsets,
            "rhythm": rhythm,
            "cut_points": cuts,
            "duration_seconds": round(len(y) / SR, 3),
        }
        artifacts: list[str] = []
        if inputs.get("output_path"):
            out = Path(inputs["output_path"])
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(data, indent=2), encoding="utf-8")
            artifacts.append(str(out))
        return ToolResult(success=True, data=data, artifacts=artifacts,
                          duration_seconds=round(time.time() - start, 2))
