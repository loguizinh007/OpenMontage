"""Professional finishing pass: the last step before delivery.

One call takes an edited video to a delivery-ready master:

* **Look** — an original procedural 3D LUT (``look``) or any ``.cube`` (``lut_path``),
  blended at ``look_intensity``.
* **Texture** — temporal film grain, a subtle vignette and light sharpening, the
  three things that most often separate "rendered" from "shot" footage.
* **Loudness mastering** — two-pass EBU R128 ``loudnorm`` to the platform's target
  (e.g. -14 LUFS / -1 dBTP for YouTube, Reels, TikTok, Shorts) with a true-peak
  ceiling, instead of single-pass guessing.
* **Delivery encode** — H.264 High, yuv420p, BT.709 tagging, ``+faststart``.

Order of operations follows a colorist's node tree: look -> texture -> encode.
Grain is added after the LUT so the LUT never "grades" the grain.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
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

# Integrated loudness / true peak / loudness range targets per destination.
LOUDNESS_TARGETS: dict[str, dict[str, float]] = {
    "youtube": {"I": -14.0, "TP": -1.0, "LRA": 11.0},
    "instagram": {"I": -14.0, "TP": -1.0, "LRA": 11.0},
    "reels": {"I": -14.0, "TP": -1.0, "LRA": 11.0},
    "tiktok": {"I": -14.0, "TP": -1.0, "LRA": 11.0},
    "shorts": {"I": -14.0, "TP": -1.0, "LRA": 11.0},
    "podcast": {"I": -16.0, "TP": -1.0, "LRA": 9.0},
    "broadcast": {"I": -23.0, "TP": -2.0, "LRA": 15.0},  # EBU R128
    "cinema_web": {"I": -18.0, "TP": -1.0, "LRA": 15.0},  # dynamic trailers/films online
}

# Named texture recipes so agents don't hand-tune numbers per video.
FINISH_PRESETS: dict[str, dict[str, float]] = {
    "none": {"grain": 0.0, "vignette": 0.0, "sharpen": 0.0},
    "subtle": {"grain": 0.15, "vignette": 0.2, "sharpen": 0.2},
    "cinematic": {"grain": 0.3, "vignette": 0.35, "sharpen": 0.15},
    "film": {"grain": 0.5, "vignette": 0.4, "sharpen": 0.0},
    "crisp_social": {"grain": 0.0, "vignette": 0.1, "sharpen": 0.4},
}

_LOUDNORM_JSON = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.S)


def _escape_filter_path(path: Path) -> str:
    return str(path.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


class FinishingPass(BaseTool):
    name = "finishing_pass"
    version = "0.1.0"
    tier = ToolTier.CORE
    capability = "enhancement"
    provider = "ffmpeg"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.DETERMINISTIC

    dependencies = ["cmd:ffmpeg", "cmd:ffprobe"]
    install_instructions = "Install FFmpeg (includes ffprobe): https://ffmpeg.org/download.html"
    agent_skills = ["ffmpeg"]

    capabilities = [
        "look_lut",
        "film_grain",
        "vignette",
        "sharpen",
        "loudness_master",
        "delivery_encode",
    ]

    input_schema = {
        "type": "object",
        "required": ["input_path"],
        "properties": {
            "input_path": {"type": "string"},
            "output_path": {"type": "string"},
            "platform": {
                "type": "string",
                "enum": list(LOUDNESS_TARGETS.keys()) + ["none"],
                "default": "youtube",
                "description": "Loudness target. 'none' leaves audio untouched (stream copy).",
            },
            "look": {
                "type": "string",
                "description": "Procedural look name from lib/looks.py (e.g. teal_orange, warm_film).",
            },
            "lut_path": {"type": "string", "description": "External .cube LUT (overrides look)."},
            "look_intensity": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.8},
            "finish": {
                "type": "string",
                "enum": list(FINISH_PRESETS.keys()),
                "default": "subtle",
                "description": "Texture recipe; individual grain/vignette/sharpen override it.",
            },
            "grain": {"type": "number", "minimum": 0, "maximum": 1},
            "vignette": {"type": "number", "minimum": 0, "maximum": 1},
            "sharpen": {"type": "number", "minimum": 0, "maximum": 1},
            "crf": {"type": "integer", "default": 18},
            "preset": {"type": "string", "default": "slow"},
            "audio_bitrate": {"type": "string", "default": "320k"},
        },
    }

    resource_profile = ResourceProfile(cpu_cores=4, ram_mb=2048, vram_mb=0, disk_mb=4000)
    idempotency_key_fields = [
        "input_path", "platform", "look", "lut_path", "look_intensity", "finish",
        "grain", "vignette", "sharpen", "crf", "preset", "audio_bitrate",
    ]
    side_effects = ["writes the finished master to output_path"]
    user_visible_verification = [
        "Compare finished master against the edit: skin tones natural, no banding",
        "Grain should be felt, not seen, on a phone screen",
        "Check reported output loudness matches the platform target (+/-1 LU)",
    ]

    # ------------------------------------------------------------------ helpers

    def _has_stream(self, path: Path, kind: str) -> bool:
        proc = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", f"{kind}:0",
             "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True,
        )
        return bool(proc.stdout.strip())

    def _measure_loudness(self, path: Path, target: dict[str, float]) -> dict[str, str]:
        af = f"loudnorm=I={target['I']}:TP={target['TP']}:LRA={target['LRA']}:print_format=json"
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", af, "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        match = _LOUDNORM_JSON.search(proc.stderr or "")
        if proc.returncode != 0 or not match:
            raise RuntimeError(f"loudness analysis failed: {(proc.stderr or '')[-400:]}")
        return json.loads(match.group(0))

    def _resolve_lut(self, inputs: dict[str, Any]) -> Path | None:
        if inputs.get("lut_path"):
            return Path(inputs["lut_path"])
        if inputs.get("look"):
            from lib.looks import ensure_lut

            return ensure_lut(inputs["look"])
        return None

    def build_video_filter(self, inputs: dict[str, Any], lut: Path | None) -> str:
        finish = dict(FINISH_PRESETS.get(inputs.get("finish", "subtle"), FINISH_PRESETS["subtle"]))
        for key in ("grain", "vignette", "sharpen"):
            if inputs.get(key) is not None:
                finish[key] = float(inputs[key])

        chain: list[str] = []
        pre = ""
        if lut is not None:
            intensity = float(inputs.get("look_intensity", 0.8))
            lut3d = f"lut3d=file='{_escape_filter_path(lut)}':interp=tetrahedral"
            if intensity >= 1.0:
                chain.append(lut3d)
            elif intensity > 0:
                pre = (
                    f"split[fp_o][fp_g];[fp_g]{lut3d}[fp_l];"
                    f"[fp_l][fp_o]blend=all_mode=normal:all_opacity={intensity:.3f}"
                )
        if finish["sharpen"] > 0:
            chain.append(f"unsharp=5:5:{0.3 + 0.9 * finish['sharpen']:.2f}:5:5:0")
        if finish["vignette"] > 0:
            # angle ~0.15 (barely there) .. ~0.5 (strong); ffmpeg default PI/5 is heavy
            chain.append(f"vignette=angle={0.15 + 0.35 * finish['vignette']:.3f}")
        if finish["grain"] > 0:
            chain.append(f"noise=c0s={max(1, round(4 + 14 * finish['grain']))}:c0f=t+u")
        chain.append("format=yuv420p")

        body = ",".join(chain)
        return f"{pre},{body}" if pre else body

    # ------------------------------------------------------------------ execute

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        input_path = Path(inputs["input_path"])
        if not input_path.exists():
            return ToolResult(success=False, error=f"Input not found: {input_path}")
        output_path = Path(
            inputs.get("output_path") or input_path.with_name(f"{input_path.stem}_master.mp4")
        )
        if output_path.resolve() == input_path.resolve():
            return ToolResult(success=False, error="output_path must differ from input_path")

        platform = inputs.get("platform", "youtube")
        if platform != "none" and platform not in LOUDNESS_TARGETS:
            return ToolResult(success=False, error=f"Unknown platform: {platform}")

        try:
            lut = self._resolve_lut(inputs)
        except KeyError as exc:
            return ToolResult(success=False, error=str(exc))
        if lut is not None and not lut.exists():
            return ToolResult(success=False, error=f"LUT not found: {lut}")

        start = time.time()
        has_video = self._has_stream(input_path, "v")
        has_audio = self._has_stream(input_path, "a")
        if not has_video:
            return ToolResult(success=False, error="Input has no video stream")

        vf = self.build_video_filter(inputs, lut)
        cmd = ["ffmpeg", "-y", "-hide_banner", "-i", str(input_path), "-filter_complex", f"[0:v:0]{vf}[vout]",
               "-map", "[vout]"]
        cmd += [
            "-c:v", "libx264", "-profile:v", "high", "-preset", inputs.get("preset", "slow"),
            "-crf", str(inputs.get("crf", 18)),
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        ]

        measured: dict[str, str] | None = None
        target = LOUDNESS_TARGETS.get(platform)
        if has_audio:
            cmd += ["-map", "0:a:0"]
            if target:
                try:
                    measured = self._measure_loudness(input_path, target)
                except RuntimeError as exc:
                    return ToolResult(success=False, error=str(exc))
                af = (
                    f"loudnorm=I={target['I']}:TP={target['TP']}:LRA={target['LRA']}"
                    f":measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
                    f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
                    f":offset={measured['target_offset']}:linear=true,aresample=48000"
                )
                cmd += ["-af", af, "-c:a", "aac", "-b:a", inputs.get("audio_bitrate", "320k"), "-ar", "48000"]
            else:
                cmd += ["-c:a", "copy"]
        cmd += ["-movflags", "+faststart", str(output_path)]

        try:
            self.run_command(cmd)
        except Exception as exc:
            return ToolResult(success=False, error=f"FFmpeg failed: {exc}")

        result_loudness = None
        if has_audio and target:
            try:
                after = self._measure_loudness(output_path, target)
                result_loudness = {
                    "integrated_lufs": float(after["input_i"]),
                    "true_peak_dbtp": float(after["input_tp"]),
                    "lra": float(after["input_lra"]),
                }
            except (RuntimeError, ValueError, KeyError):
                result_loudness = None

        return ToolResult(
            success=True,
            data={
                "input": str(input_path),
                "output": str(output_path),
                "platform": platform,
                "loudness_target": target,
                "loudness_before": {
                    "integrated_lufs": float(measured["input_i"]),
                    "true_peak_dbtp": float(measured["input_tp"]),
                } if measured else None,
                "loudness_after": result_loudness,
                "lut": str(lut) if lut else None,
                "video_filter": vf,
            },
            artifacts=[str(output_path)],
            duration_seconds=round(time.time() - start, 2),
        )

    @staticmethod
    def list_platforms() -> dict[str, dict[str, float]]:
        return dict(LOUDNESS_TARGETS)


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
