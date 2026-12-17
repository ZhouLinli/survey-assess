"""Backward-compatible wrapper; accepts the same CLI flags as project-root run.py."""
from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[2] / "run.py"), run_name="__main__")
