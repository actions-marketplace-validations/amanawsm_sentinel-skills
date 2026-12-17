# sentinel-ignore-file  (test helpers)
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TempProject(unittest.TestCase):
    """Each test gets an empty project folder and a private HOME / SENTINEL_HOME."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="sentinel-test-")).resolve()
        self.root = self.tmp / "proj"
        self.root.mkdir()
        self._env = {k: os.environ.get(k) for k in ("HOME", "SENTINEL_HOME")}
        os.environ["HOME"] = str(self.tmp / "home")
        os.environ["SENTINEL_HOME"] = str(self.tmp / "home" / ".sentinel")

    def tearDown(self):
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, rel: str, text: str) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p
