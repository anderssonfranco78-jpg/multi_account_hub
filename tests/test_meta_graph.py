"""Meta Graph API probing (Instagram Reels + Facebook Reels) with clean fallback when no token."""

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import hub_engine
from hub_engine import HubEngine

ROOT = Path(__file__).resolve().parent.parent


def fake_graph(path, params, token, timeout=15.0):
    if path == "1784":
        return {"followers_count": 120, "media_count": 2, "username": "x"}
    if path == "1784/media":
        return {"data": [
            {"id": "m1", "media_type": "VIDEO", "media_product_type": "REELS", "timestamp": "2026-12-15T15:00:00+0000"},
            {"id": "m2", "media_type": "IMAGE", "media_product_type": "FEED", "timestamp": "2026-12-14T15:00:00+0000"},
        ]}
    if path == "m1/insights":
        return {"data": [{"name": "views", "values": [{"value": 900}]}, {"name": "reach", "values": [{"value": 700}]}]}
    if path == "999":
        return {"followers_count": 40, "access_token": "PAGE_TOKEN"}
    if path == "999/video_reels":
        assert token == "PAGE_TOKEN"
        return {"data": [{"id": "v1", "created_time": "2026-12-15T16:00:00+0000"},
                         {"id": "v2", "created_time": "2026-12-13T16:00:00+0000"}]}
    if path.endswith("/video_insights"):
        return {"data": [{"name": "blue_reels_play_count", "values": [{"value": 300}]},
                         {"name": "post_impressions_unique", "values": [{"value": 250}]}]}
    raise AssertionError(f"unexpected path {path}")


class TestMetaGraphProbe(unittest.TestCase):
    def test_instagram_reels_real_views_and_reach(self):
        with mock.patch.object(HubEngine, "_graph_get", side_effect=fake_graph):
            res = HubEngine._probe_meta_graph("instagram_reels", {"ig_user_id": "1784"}, "TOKEN")
        self.assertEqual(res["fuente_metricas"], "meta_graph_api")
        self.assertEqual(res["seguidores"], 120)
        self.assertEqual(res["videos_publicados"], 1)  # only the reel, not the photo
        self.assertEqual(res["reproducciones_totales"], 900)
        self.assertEqual(res["alcance_total"], 700)
        self.assertEqual(res["ultimo_post"], "2026-12-15")

    def test_facebook_reels_uses_page_token(self):
        with mock.patch.object(HubEngine, "_graph_get", side_effect=fake_graph):
            res = HubEngine._probe_meta_graph("facebook_reels", {"fb_page_id": "999"}, "SYSTEM_TOKEN")
        self.assertEqual(res["seguidores"], 40)
        self.assertEqual(res["videos_publicados"], 2)
        self.assertEqual(res["reproducciones_totales"], 600)
        self.assertNotIn("alcance_total", res)  # Meta has no valid reach metric for Reels

    def test_no_token_uses_public_fallback_without_calling_graph(self):
        with mock.patch.object(HubEngine, "_graph_get") as g, \
             mock.patch.object(HubEngine, "_probe_public_channel", return_value={"fuente_metricas": "bloqueado_por_meta_sin_login"}):
            res = HubEngine._probe_channel("instagram_reels", {"ig_user_id": "1784"}, "")
        g.assert_not_called()
        self.assertEqual(res["fuente_metricas"], "bloqueado_por_meta_sin_login")

    def test_api_error_falls_back_and_reports_error(self):
        with mock.patch.object(HubEngine, "_graph_get", side_effect=OSError("boom")), \
             mock.patch.object(HubEngine, "_probe_public_channel", return_value={}):
            res = HubEngine._probe_channel("facebook_reels", {"fb_page_id": "999"}, "TOKEN")
        self.assertEqual(res.get("meta_error"), "OSError")

    def test_token_goes_in_header_not_url(self):
        captured = {}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"{}"

        def fake_open(req, timeout=0):
            captured["url"] = req.full_url
            captured["auth"] = req.get_header("Authorization")
            return Resp()

        with mock.patch("urllib.request.urlopen", side_effect=fake_open):
            HubEngine._graph_get("1784", {"fields": "username"}, "SECRET123")
        self.assertNotIn("SECRET123", captured["url"])
        self.assertEqual(captured["auth"], "Bearer SECRET123")

    def test_token_resolution_per_product_then_shared(self):
        biz = {"credenciales_aisladas": {"api_keys_refs": {"meta_graph_env": "META_TOKEN_TESTX"}}}
        with mock.patch.dict(os.environ, {"META_GRAPH_ACCESS_TOKEN": "SHARED"}, clear=False):
            os.environ.pop("META_TOKEN_TESTX", None)
            self.assertEqual(HubEngine._meta_token_for(biz), "SHARED")
            with mock.patch.dict(os.environ, {"META_TOKEN_TESTX": "OWN"}):
                self.assertEqual(HubEngine._meta_token_for(biz), "OWN")
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(HubEngine._meta_token_for({}), "")


class TestRealCatalogHasMetaIds(unittest.TestCase):
    def test_every_business_has_meta_ids_wired_to_channels(self):
        data = json.loads((ROOT / "data" / "negocios.json").read_text(encoding="utf-8"))
        for b in data["businesses"]:
            ids = b.get("meta_ids") or {}
            for key in ("business_id", "fb_page_id", "ig_user_id", "ig_handle"):
                self.assertTrue(str(ids.get(key, "")).strip(), f"{b['id']} missing meta_ids.{key}")
            ch = b["cluster_canales"]
            self.assertEqual(ch["instagram_reels"]["ig_user_id"], ids["ig_user_id"])
            self.assertEqual(ch["facebook_reels"]["fb_page_id"], ids["fb_page_id"])
            self.assertEqual(ch["instagram_reels"]["handle"], ids["ig_handle"])


class TestRefreshWithMetaToken(unittest.TestCase):
    def test_refresh_probe_live_writes_meta_metrics(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        dst = Path(tmp) / "negocios.json"
        shutil.copy2(ROOT / "data" / "negocios.json", dst)
        engine = HubEngine(str(dst))
        biz = engine.get_business("spinerelief-pro")
        ig_id, page_id = biz["meta_ids"]["ig_user_id"], biz["meta_ids"]["fb_page_id"]

        def graph(path, params, token, timeout=15.0):
            return fake_graph(path.replace(ig_id, "1784").replace(page_id, "999"), params, token, timeout)

        with mock.patch.dict(os.environ, {"META_GRAPH_ACCESS_TOKEN": "SYSTEM_TOKEN_XYZ"}), \
             mock.patch.object(HubEngine, "_graph_get", side_effect=graph), \
             mock.patch.object(HubEngine, "_probe_public_channel", return_value={}):
            out = engine.refresh_metrics("spinerelief-pro", probe_live=True)
        ig, fb = out["cluster_canales"]["instagram_reels"], out["cluster_canales"]["facebook_reels"]
        self.assertEqual(ig["fuente_metricas"], "meta_graph_api")
        self.assertGreaterEqual(ig["reproducciones_totales"], 900)
        self.assertEqual(ig["alcance_total"], 700)
        self.assertEqual(fb["fuente_metricas"], "meta_graph_api")
        self.assertGreaterEqual(fb["reproducciones_totales"], 600)
        saved = dst.read_text(encoding="utf-8")
        self.assertNotIn("PAGE_TOKEN", saved)  # tokens are never persisted
        self.assertNotIn("SYSTEM_TOKEN_XYZ", saved)


if __name__ == "__main__":
    unittest.main()
