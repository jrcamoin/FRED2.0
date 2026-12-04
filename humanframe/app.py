"""Run FRED in HumanFrame with disposable demo data and no hardware adapters."""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    for key in list(os.environ):
        if key.startswith("ROBOT_"):
            del os.environ[key]
    os.environ["ROBOT_OFFLINE_MODE"] = "1"

    launcher_dir = Path(__file__).resolve().parent
    source_dir = launcher_dir / "src"
    if not source_dir.is_dir():
        source_dir = launcher_dir.parent / "src"
    sys.path.insert(0, str(source_dir))
    from dementia_care_robot.web import serve

    with TemporaryDirectory(prefix="fred-simulator-") as data_dir:
        serve(
            data_dir=data_dir,
            port=int(os.environ.get("HUMANFRAME_PORT", "8123")),
            head_port=None,
        )
