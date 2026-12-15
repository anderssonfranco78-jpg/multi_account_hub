"""PC and GitHub run the same engine: the PC reads the same token names from a git-ignored .env."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import hub_engine

ROOT = Path(__file__).resolve().parent.parent


class TestLocalEnv(unittest.TestCase):
    def test_loads_without_overriding_existing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".env"
            p.write_text("# c\nMETA_GRAPH_ACCESS_TOKEN=abc123\nYT_API_KEY=\"yt\"\nEXISTING=new\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"EXISTING": "kept"}, clear=False):
                os.environ.pop("META_GRAPH_ACCESS_TOKEN", None)
                os.environ.pop("YT_API_KEY", None)
                n = hub_engine.load_local_env(str(p))
                self.assertEqual(n, 2)
                self.assertEqual(os.environ["META_GRAPH_ACCESS_TOKEN"], "abc123")
                self.assertEqual(os.environ["YT_API_KEY"], "yt")
                self.assertEqual(os.environ["EXISTING"], "kept")

    def test_missing_file_is_fine(self):
        self.assertEqual(hub_engine.load_local_env(os.path.join(tempfile.gettempdir(), "no_existe_123.env")), 0)

    def test_env_file_is_git_ignored(self):
        self.assertIn(".env", (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines())
