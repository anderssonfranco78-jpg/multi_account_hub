"""On-demand live refresh helper: run matching and the console summary (no network)."""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import actualizar_ahora as aa  # noqa: E402


class TestFindRun(unittest.TestCase):
    def test_picks_newest_dispatch_after_start(self):
        since = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)
        runs = [
            {"id": 1, "event": "workflow_dispatch", "created_at": "2026-12-16T11:00:00Z"},
            {"id": 2, "event": "schedule", "created_at": "2026-12-16T12:00:10Z"},
            {"id": 3, "event": "workflow_dispatch", "created_at": "2026-12-16T12:00:02Z"},
            {"id": 4, "event": "workflow_dispatch", "created_at": "2026-12-16T11:59:57Z"},  # within 5 s tolerance
        ]
        self.assertEqual(aa.find_dispatched_run(runs, since)["id"], 3)
        self.assertIsNone(aa.find_dispatched_run(runs[:2], since))


class TestSummary(unittest.TestCase):
    def test_summary_lists_every_product_and_sources(self):
        data = json.loads((ROOT / "data" / "negocios.json").read_text(encoding="utf-8"))
        out = aa.summarize(data)
        for b in data["businesses"]:
            self.assertIn(b["nombre"].replace("™", "")[:19], out)
        self.assertIn("Acumulado total", out)

    def test_meta_data_and_errors_are_shown(self):
        data = {"updated_at": "x", "businesses": [{
            "id": "t", "nombre": "TestX", "status": "activo",
            "metricas_resumen": {"account_health_score": 80, "videos_hoy": 1, "vistas_hoy": 50},
            "cluster_canales": {
                "youtube_shorts": {"videos_publicados": 1, "reproducciones_totales": 10, "fuente_metricas": "youtube_rss_publico"},
                "instagram_reels": {"videos_publicados": 2, "reproducciones_totales": 900, "fuente_metricas": "meta_graph_api"},
                "facebook_reels": {"fuente_metricas": "bloqueado_por_meta_sin_login", "meta_error": "Invalid OAuth"},
            }}]}
        out = aa.summarize(data)
        self.assertIn("2 / 900 (API Meta)", out)
        self.assertIn("— (sin token)", out)
        self.assertIn("Invalid OAuth", out)
        self.assertIn("3 videos · 910 vistas", out)

    def test_no_token_exits_cleanly(self):
        with mock.patch.object(aa, "github_token", return_value=""):
            self.assertEqual(aa.main([]), 2)


if __name__ == "__main__":
    unittest.main()
