"""One-command pipeline runner (Windows + Linux)."""

import subprocess
import sys
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    detect = root / "pipeline" / "detect.py"
    cmd = [
        sys.executable,
        str(detect),
        "--clips",
        str(root / "data" / "clips"),
        "--layout",
        str(root / "data" / "store_layout.json"),
        "--output",
        str(root / "output" / "events.jsonl"),
    ]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
