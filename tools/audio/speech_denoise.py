"""AI speech denoising for dialogue, voice-over and talking-head footage.

Clean dialogue is what audiences notice first. This tool removes background
noise (fans, traffic, room hum, street) from speech while keeping the voice
natural, then hands the clean track back in the original container.

Engines:

* ``deepfilternet`` — DeepFilterNet 3, an open-source (MIT/Apache-2.0) neural
  speech enhancer that runs in real time on CPU. Install with
  ``pip install deepfilternet`` (provides the ``deepFilter`` CLI).
* ``ffmpeg`` — classic FFT denoiser (``afftdn``) with noise tracking; always
  available, good for steady hiss, weaker on changing noise.

``auto`` picks DeepFilterNet when installed. ``mix`` (0..1) blends a little of
the original back in to avoid the "underwater" sound of over-processing.
"""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    ToolResult,
    ToolStability,
    ToolTier,
)

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
FFMPEG_DENOISE = "highpass=f=70,afftdn=nr=14:nf=-35:tn=1,lowpass=f=16000"


def deepfilter_available() -> bool:
    return shutil.which("deepFilter") is not None


class SpeechDenoise(BaseTool):
    name = "speech_denoise"
    version = "0.1.0"
    tier = ToolTier.CORE
    capability = "audio_processing"
    provider = "deepfilternet"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC

    dependencies = ["cmd:ffmpeg"]
    install_instructions = (
        "Install FFmpeg. For neural denoising: `pip install deepfilternet` "
        "(https://github.com/Rikorose/DeepFilterNet, MIT/Apache-2.0)."
    )
    agent_skills = ["ffmpeg"]

    capabilities = ["speech_denoise", "noise_reduction", "dialogue_cleanup"]

    input_schema = {
        "type": "object",
        "required": ["input_path"],
        "properties": {
            "input_path": {"type": "string", "description": "Audio or video file with speech"},
            "output_path": {"type": "string"},
            "engine": {"type": "string", "enum": ["auto", "deepfilternet", "ffmpeg"], "default": "auto"},
            "mix": {
                "type": "number", "minimum": 0, "maximum": 1, "default": 0.9,
                "description": "Share of the denoised signal (1 = fully denoised, 0.85-0.95 sounds most natural)",
            },
        },
    }

    resource_profile = ResourceProfile(cpu_cores=2, ram_mb=2048, vram_mb=0, disk_mb=1000)
    idempotency_key_fields = ["input_path", "engine", "mix"]
    side_effects = ["writes denoised audio/video to output_path"]
    user_visible_verification = [
        "Listen on headphones: noise gone, consonants (s, t, f) still crisp",
        "No warbling or 'underwater' artifacts; lower mix if present",
    ]

    def _run_deepfilter(self, wav_in: Path, workdir: Path) -> Path:
        outdir = workdir / "df_out"
        outdir.mkdir(exist_ok=True)
        self.run_command(["deepFilter", "--compensate-delay", str(wav_in), "-o", str(outdir)])
        produced = sorted(outdir.glob("*.wav"))
        if not produced:
            raise RuntimeError("deepFilter produced no output")
        return produced[0]

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        src = Path(inputs["input_path"])
        if not src.exists():
            return ToolResult(success=False, error=f"Input not found: {src}")
        is_video = src.suffix.lower() in VIDEO_EXTS
        default_out = src.with_name(f"{src.stem}_denoised{src.suffix if is_video else '.wav'}")
        out = Path(inputs.get("output_path") or default_out)
        engine = inputs.get("engine", "auto")
        if engine == "auto":
            engine = "deepfilternet" if deepfilter_available() else "ffmpeg"
        if engine == "deepfilternet" and not deepfilter_available():
            return ToolResult(success=False, error="DeepFilterNet not installed: pip install deepfilternet")
        mix = float(inputs.get("mix", 0.9))
        start = time.time()

        with tempfile.TemporaryDirectory(prefix="om_denoise_") as tmp:
            work = Path(tmp)
            wav_in = work / "speech.wav"
            try:
                self.run_command(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vn",
                                  "-ar", "48000", "-c:a", "pcm_s16le", str(wav_in)])
                if engine == "deepfilternet":
                    clean = self._run_deepfilter(wav_in, work)
                else:
                    clean = work / "clean.wav"
                    self.run_command(["ffmpeg", "-y", "-v", "error", "-i", str(wav_in),
                                      "-af", FFMPEG_DENOISE, str(clean)])

                blended = clean
                if mix < 1.0:
                    blended = work / "blended.wav"
                    self.run_command([
                        "ffmpeg", "-y", "-v", "error", "-i", str(clean), "-i", str(wav_in),
                        "-filter_complex",
                        f"[0:a]volume={mix:.3f}[c];[1:a]volume={1 - mix:.3f}[o];"
                        "[c][o]amix=inputs=2:normalize=0:duration=first",
                        str(blended),
                    ])

                if is_video:
                    self.run_command([
                        "ffmpeg", "-y", "-v", "error", "-i", str(src), "-i", str(blended),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                        "-shortest", str(out),
                    ])
                else:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    if out.suffix.lower() == ".wav":
                        shutil.copyfile(blended, out)
                    else:
                        self.run_command(["ffmpeg", "-y", "-v", "error", "-i", str(blended), str(out)])
            except Exception as exc:
                return ToolResult(success=False, error=f"Denoise failed ({engine}): {exc}")

        return ToolResult(
            success=True,
            data={"input": str(src), "output": str(out), "engine": engine, "mix": mix},
            artifacts=[str(out)],
            duration_seconds=round(time.time() - start, 2),
        )
