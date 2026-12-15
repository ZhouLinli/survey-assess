"""兼容原入口；从任何工作目录运行此文件，参数同项目根目录 run.py。"""
from pathlib import Path
import runpy

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[2] / "run.py"), run_name="__main__")
