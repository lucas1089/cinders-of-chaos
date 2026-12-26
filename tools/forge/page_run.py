"""Runs cases of page_cases.js, the Forge's real page in node, against a Forge server of its own that writes nothing in the repository.
Used by the tests of the pages."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

FORGE_DIR = Path(__file__).resolve().parent
REPO_DIR = FORGE_DIR.parent.parent
for folder in (FORGE_DIR, REPO_DIR / "tools" / "ci"):
    if str(folder) not in sys.path:
        sys.path.append(str(folder))
import testskip  # noqa: E402
import forge  # noqa: E402
from core.config import ForgeConfig  # noqa: E402


def run(test: unittest.TestCase, *cases: str) -> None:
    node = testskip.which("node", part="the pages of the Forge")
    if not node:
        test.skipTest("testskip.which found no node")
    with tempfile.TemporaryDirectory() as tmp:
        server, app = forge.create_server(port=0, config_path=Path(tmp) / "forge.json", cfg=ForgeConfig(repo_dir=str(REPO_DIR)))
        app.editor.root = Path(tmp) / "maps"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            r = subprocess.run([node, str(FORGE_DIR / "page_cases.js"), f"http://127.0.0.1:{server.server_address[1]}", *cases],
                               capture_output=True, text=True, encoding="utf-8", timeout=400)
        finally:
            server.shutdown()
            server.server_close()
    test.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    test.assertEqual(r.stdout.count("ok "), len(cases), r.stdout)
