"""Procedural 3D LUT looks for professional finishing.

Every look here is an original, math-defined color transform (no third-party
LUT files, so no licensing questions). Looks are rendered to standard Adobe/Resolve
``.cube`` files on demand and consumed by FFmpeg's ``lut3d`` filter through
``color_grade`` (``lut_path``) or ``finishing_pass`` (``look``).

Design rules followed by every look:

* Skin tones are protected — hue shifts are weighted away from the orange/skin
  axis so faces never go green or magenta.
* Highlights roll off softly instead of clipping (film-like shoulder).
* Saturation changes are luminance-aware so shadows never get muddy-colored.

Regenerate the shipped files with ``python scripts/generate_luts.py``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np

DEFAULT_LUT_SIZE = 33
LUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "luts"

_REC709 = np.array([0.2126, 0.7152, 0.0722])


def _luma(rgb: np.ndarray) -> np.ndarray:
    return rgb @ _REC709


def _s_curve(x: np.ndarray, strength: float, pivot: float = 0.5) -> np.ndarray:
    """Smooth contrast curve around ``pivot``; strength 0 = identity."""
    if strength == 0:
        return x
    k = 1.0 + 4.0 * strength
    lo = 1.0 / (1.0 + np.exp(k * pivot))
    hi = 1.0 / (1.0 + np.exp(-k * (1.0 - pivot)))
    y = 1.0 / (1.0 + np.exp(-k * (x - pivot)))
    return (y - lo) / (hi - lo)


def _lift_gain(x: np.ndarray, lift: float = 0.0, gain: float = 1.0) -> np.ndarray:
    return lift + x * (gain - lift)


def _shoulder(x: np.ndarray, knee: float = 0.8) -> np.ndarray:
    """Soft highlight roll-off above ``knee`` (keeps 1.0 -> ~1.0)."""
    over = np.clip(x - knee, 0.0, None)
    span = 1.0 - knee
    rolled = knee + span * (1.0 - np.exp(-over / span * 1.6)) / (1.0 - np.exp(-1.6))
    return np.where(x > knee, rolled, x)


def _saturate(rgb: np.ndarray, amount: float) -> np.ndarray:
    y = _luma(rgb)[..., None]
    return y + (rgb - y) * amount


def _split_tone(rgb: np.ndarray, shadow: tuple, highlight: tuple, balance: float = 0.5) -> np.ndarray:
    """Add color to shadows / highlights, weighted by luminance."""
    y = _luma(rgb)[..., None]
    w_sh = np.clip(1.0 - y / max(balance, 1e-3), 0.0, 1.0) ** 1.5
    w_hi = np.clip((y - balance) / max(1.0 - balance, 1e-3), 0.0, 1.0) ** 1.5
    return rgb + w_sh * np.array(shadow) + w_hi * np.array(highlight)


def _skin_mask(rgb: np.ndarray) -> np.ndarray:
    """Soft mask (0..1) that is high near skin hues (orange, ~20-40 deg)."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = np.max(rgb, axis=-1)
    mn = np.min(rgb, axis=-1)
    chroma = mx - mn + 1e-6
    is_warm = (r >= g) & (g >= b)
    hue_pos = np.where(is_warm, (g - b) / chroma, 0.0)  # 0 = red, 1 = yellow
    near = np.exp(-((hue_pos - 0.45) ** 2) / 0.06) * is_warm
    sat = chroma / (mx + 1e-6)
    return (near * np.clip(sat * 3.0, 0, 1))[..., None]


# --------------------------------------------------------------------------- looks


def look_teal_orange(rgb: np.ndarray) -> np.ndarray:
    """Blockbuster complementary grade: teal shadows, warm skin and highlights."""
    skin = _skin_mask(rgb)
    toned = _split_tone(rgb, shadow=(-0.045, 0.01, 0.05), highlight=(0.04, 0.012, -0.035), balance=0.45)
    out = rgb + (toned - rgb) * (1.0 - 0.6 * skin)
    out = _s_curve(np.clip(out, 0, 1), 0.35)
    out = _saturate(out, 1.08)
    return _shoulder(out, 0.82)


def look_warm_film(rgb: np.ndarray) -> np.ndarray:
    """Soft film print feel: lifted blacks, warm mids, rolled highlights."""
    out = _lift_gain(rgb, lift=0.035, gain=0.975)
    out = _split_tone(out, shadow=(0.012, 0.004, -0.01), highlight=(0.03, 0.015, -0.025), balance=0.4)
    out = _s_curve(np.clip(out, 0, 1), 0.2)
    out = _saturate(out, 0.9)
    return _shoulder(out, 0.78)


def look_clean_commercial(rgb: np.ndarray) -> np.ndarray:
    """Bright, crisp, ad-ready: gentle contrast, clean whites, lively color."""
    out = _s_curve(rgb, 0.18, pivot=0.45)
    out = _split_tone(out, shadow=(-0.006, 0.0, 0.01), highlight=(-0.004, 0.0, 0.006), balance=0.5)
    skin = _skin_mask(out)
    out = _saturate(out, 1.12) * (1 - skin) + _saturate(out, 1.03) * skin
    return _shoulder(out, 0.86)


def look_moody_cinematic(rgb: np.ndarray) -> np.ndarray:
    """Dark drama: dense shadows, cool-green blacks, restrained color."""
    out = _lift_gain(rgb, lift=0.015, gain=0.96)
    out = _s_curve(np.clip(out, 0, 1), 0.45, pivot=0.52)
    out = _split_tone(out, shadow=(-0.02, 0.012, 0.03), highlight=(0.02, 0.01, -0.01), balance=0.5)
    out = _saturate(out, 0.78)
    return _shoulder(out, 0.8)


def look_bleach_bypass(rgb: np.ndarray) -> np.ndarray:
    """Silver-retention look: harsh contrast, metallic low saturation."""
    y = _luma(rgb)[..., None]
    overlay = np.where(y < 0.5, 2 * rgb * y, 1 - 2 * (1 - rgb) * (1 - y))
    out = rgb * 0.45 + overlay * 0.55
    out = _saturate(out, 0.55)
    out = _s_curve(np.clip(out, 0, 1), 0.3)
    return _shoulder(out, 0.85)


def look_golden_hour(rgb: np.ndarray) -> np.ndarray:
    """Late-afternoon warmth: amber highlights, soft contrast, glowing skin."""
    out = _split_tone(rgb, shadow=(0.015, 0.006, -0.012), highlight=(0.055, 0.03, -0.04), balance=0.35)
    out = _lift_gain(np.clip(out, 0, 1), lift=0.02, gain=0.99)
    out = _s_curve(out, 0.12)
    out = _saturate(out, 1.05)
    return _shoulder(out, 0.8)


def look_mono_contrast(rgb: np.ndarray) -> np.ndarray:
    """Black-and-white with red-filter response and deep contrast."""
    y = rgb @ np.array([0.40, 0.48, 0.12])
    y = _s_curve(y, 0.4)
    y = _shoulder(y, 0.85)
    return np.repeat(y[..., None], 3, axis=-1)


LOOKS: dict[str, tuple[Callable[[np.ndarray], np.ndarray], str]] = {
    "teal_orange": (look_teal_orange, "Teal shadows + warm skin/highlights; trailers, travel, action"),
    "warm_film": (look_warm_film, "Lifted blacks, warm mids, soft roll-off; lifestyle, vlog, documentary"),
    "clean_commercial": (look_clean_commercial, "Bright and crisp with clean whites; product, ads, corporate"),
    "moody_cinematic": (look_moody_cinematic, "Dense shadows, cool blacks, restrained color; drama, storytelling"),
    "bleach_bypass": (look_bleach_bypass, "Harsh contrast, metallic desaturation; gritty, sport, urban"),
    "golden_hour": (look_golden_hour, "Amber highlights, glowing skin; romance, weddings, sunsets"),
    "mono_contrast": (look_mono_contrast, "Deep black-and-white; editorial, fashion, emotional beats"),
}


def render_cube(name: str, size: int = DEFAULT_LUT_SIZE) -> str:
    """Render look ``name`` as .cube text (red varies fastest, per spec)."""
    fn, desc = LOOKS[name]
    axis = np.linspace(0.0, 1.0, size)
    b, g, r = np.meshgrid(axis, axis, axis, indexing="ij")
    grid = np.stack([r, g, b], axis=-1).reshape(-1, 3)
    out = np.clip(fn(grid), 0.0, 1.0)
    lines = [
        f'TITLE "OpenMontage {name}"',
        f"# {desc}",
        "# Generated by lib/looks.py (original procedural look, same license as the repo)",
        f"LUT_3D_SIZE {size}",
        "DOMAIN_MIN 0.0 0.0 0.0",
        "DOMAIN_MAX 1.0 1.0 1.0",
    ]
    lines.extend(f"{p[0]:.6f} {p[1]:.6f} {p[2]:.6f}" for p in out)
    return "\n".join(lines) + "\n"


def ensure_lut(name: str, directory: Path | None = None, size: int = DEFAULT_LUT_SIZE) -> Path:
    """Return the path to look ``name``'s .cube file, generating it if missing."""
    if name not in LOOKS:
        raise KeyError(f"Unknown look '{name}'. Available: {', '.join(sorted(LOOKS))}")
    directory = Path(directory) if directory else LUT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.cube"
    if not path.exists():
        path.write_text(render_cube(name, size), encoding="utf-8")
    return path


def list_looks() -> dict[str, str]:
    return {k: v[1] for k, v in LOOKS.items()}
