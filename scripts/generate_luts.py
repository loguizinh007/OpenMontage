"""Generate the OpenMontage procedural looks as .cube 3D LUT files.

Usage:
    python scripts/generate_luts.py [--size 33] [--out assets/luts] [--look teal_orange ...]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.looks import DEFAULT_LUT_SIZE, LOOKS, LUT_DIR, render_cube  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=DEFAULT_LUT_SIZE)
    parser.add_argument("--out", type=Path, default=LUT_DIR)
    parser.add_argument("--look", action="append", choices=sorted(LOOKS))
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    for name in args.look or sorted(LOOKS):
        path = args.out / f"{name}.cube"
        path.write_text(render_cube(name, args.size), encoding="utf-8")
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
