import os
import time
from pathlib import Path

from agent_roomba.projects import scan_project_junk


def test_scan_stale_node_modules(tmp_path: Path):
    proj = tmp_path / "app"
    nm = proj / "node_modules"
    nm.mkdir(parents=True)
    (nm / "pkg").mkdir()
    (nm / "pkg" / "index.js").write_text("x", encoding="utf-8")
    # Make project look old: set project file mtime far in the past
    src = proj / "index.js"
    src.write_text("hi", encoding="utf-8")
    old = time.time() - 40 * 86400
    os.utime(src, (old, old))
    os.utime(proj, (old, old))

    hits = scan_project_junk([tmp_path], older_than_days=30)
    kinds = {h.kind for h in hits}
    assert "node_modules" in kinds
