"""Per-video detail (videos_recientes) for YouTube, Instagram and Facebook, with comment texts. No network."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hub_engine import HubEngine

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import actualizar_ahora as aa  # noqa: E402

SHORTS_HTML = (
    '"accessibilityLabel":"12 subscribers, 2 videos",'
    '"entityId":"shorts-shelf-item-AAAAAAAAAAA","accessibilityText":"New one #shorts, 1.2 thousand views - play Short",'
    '"entityId":"shorts-shelf-item-BBBBBBBBBBB","accessibilityText":"Old one #shorts, 539 views - play Short",'
)
PAGES = {
    "AAAAAAAAAAA": '"viewCount":"1234","likeCount":"20","publishDate":"2026-12-17T17:00:14-08:00"',
    "BBBBBBBBBBB": '"viewCount":"540","likeCount":"8","publishDate":"2026-12-15T08:00:00-08:00"',
}


def fake_http(url, headers, timeout, limit=3_000_000):
    if "feeds/videos.xml" in url:
        raise OSError("503")  # YouTube RSS down: web pages must still fill everything
    if url.endswith("/shorts"):
        return SHORTS_HTML
    for vid, html in PAGES.items():
        if url.endswith("/shorts/" + vid):
            return html
    raise AssertionError(url)


class TestYouTubeKeyless(unittest.TestCase):
    def test_parse_count(self):
        self.assertEqual(HubEngine._parse_count("1.2 thousand views"), 1200)
        self.assertEqual(HubEngine._parse_count("539 views"), 539)
        self.assertEqual(HubEngine._parse_count("3.4K"), 3400)
        self.assertEqual(HubEngine._parse_count("No views"), 0)

    def test_web_fallback_builds_videos_recientes(self):
        with mock.patch.object(HubEngine, "_http_text", side_effect=fake_http), \
             mock.patch.dict(os.environ, {"YT_API_KEY": ""}):
            res = HubEngine._probe_youtube("https://www.youtube.com/channel/UCVfZXbrQkf0LQjyj0FLx1OA", {}, 5)
        self.assertEqual(res["seguidores"], 12)
        self.assertEqual(res["fuente_metricas"], "youtube_web_publico")
        self.assertEqual(res["videos_publicados"], 2)
        self.assertEqual(res["reproducciones_totales"], 1774)
        first = res["videos_recientes"][0]
        self.assertEqual(first["id"], "AAAAAAAAAAA")  # newest first
        self.assertEqual((first["vistas"], first["likes"]), (1234, 20))
        self.assertEqual(first["url"], "https://www.youtube.com/shorts/AAAAAAAAAAA")
        self.assertEqual(first["titulo"], "New one #shorts")
        self.assertIsNone(first["comentarios"])  # not public without YT_API_KEY: never invented
        self.assertEqual(res["ultimo_post"], "2026-12-17")


def fake_graph(path, params, token, timeout=15.0):
    if path == "1784":
        return {"followers_count": 55, "username": "acct"}
    if path == "1784/media":
        return {"data": [
            {"id": "m1", "media_type": "VIDEO", "media_product_type": "REELS", "timestamp": "2026-12-14T15:00:00+0000",
             "caption": "Older reel", "permalink": "https://www.instagram.com/reel/OLD/", "like_count": 3, "comments_count": 0},
            {"id": "m2", "media_type": "VIDEO", "media_product_type": "REELS", "timestamp": "2026-12-16T15:00:00+0000",
             "caption": "x" * 200, "permalink": "https://www.instagram.com/reel/NEW/", "like_count": 9, "comments_count": 2},
        ]}
    if path.endswith("/insights"):
        return {"data": [{"name": "views", "values": [{"value": 100}]}, {"name": "reach", "values": [{"value": 80}]}]}
    if path == "999":
        return {"followers_count": 7, "access_token": "PT"}
    if path == "999/video_reels":
        if "likes" in params.get("fields", ""):
            raise OSError("(#100) field rejected")  # rich fields refused -> basic fields
        return {"data": [{"id": "v1", "created_time": "2026-12-15T16:00:00+0000"}]}
    if path.endswith("/video_insights"):
        return {"data": [{"name": params["metric"], "values": [{"value": 30}]}]}
    raise AssertionError(path)


class TestMetaVideos(unittest.TestCase):
    def test_instagram_videos_recientes(self):
        with mock.patch.object(HubEngine, "_graph_get", side_effect=fake_graph):
            res = HubEngine._probe_meta_graph("instagram_reels", {"ig_user_id": "1784"}, "T")
        vids = res["videos_recientes"]
        self.assertEqual([v["id"] for v in vids], ["m2", "m1"])
        self.assertEqual((vids[0]["likes"], vids[0]["comentarios"], vids[0]["vistas"]), (9, 2, 100))
        self.assertEqual(vids[0]["url"], "https://www.instagram.com/reel/NEW/")
        self.assertLessEqual(len(vids[0]["titulo"]), 80)

    def test_facebook_falls_back_to_basic_fields(self):
        with mock.patch.object(HubEngine, "_graph_get", side_effect=fake_graph):
            res = HubEngine._probe_meta_graph("facebook_reels", {"fb_page_id": "999"}, "T")
        v = res["videos_recientes"][0]
        self.assertEqual(v["vistas"], 30)
        self.assertEqual(v["url"], "https://www.facebook.com/reel/v1")
        self.assertIsNone(v["likes"])


class TestCommentsAndRefresh(unittest.TestCase):
    def test_attach_comment_texts_by_link(self):
        index = {HubEngine._norm_link("https://instagram.com/reel/NEW"): [{"autor": "@ana", "texto": "price?", "fecha": "2026-12-16"}]}
        out = HubEngine._attach_comment_texts([{"id": "m2", "url": "https://www.instagram.com/reel/NEW/", "comentarios": 0}], index)
        self.assertEqual(out[0]["comentarios_texto"][0]["texto"], "price?")
        self.assertEqual(out[0]["comentarios"], 1)

    def test_refresh_saves_videos_and_comment_texts(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        shutil.copy2(ROOT / "data" / "negocios.json", Path(tmp) / "negocios.json")
        (Path(tmp) / "comentarios_pendientes.json").write_text(json.dumps({"preguntas_reales": [
            {"permalink": "https://www.instagram.com/reel/NEW/", "texto": "How much?", "autor": "@bob", "fecha": "2026-12-16", "tipo": "pregunta_real"}]}), encoding="utf-8")
        engine = HubEngine(str(Path(tmp) / "negocios.json"))
        biz = engine.get_business("babyhalo-pro")
        ig_id, page_id = biz["meta_ids"]["ig_user_id"], biz["meta_ids"]["fb_page_id"]

        def graph(path, params, token, timeout=15.0):
            return fake_graph(path.replace(ig_id, "1784").replace(page_id, "999"), params, token, timeout)

        with mock.patch.dict(os.environ, {"META_GRAPH_ACCESS_TOKEN": "TOK", "YT_API_KEY": ""}), \
             mock.patch.object(HubEngine, "_graph_get", side_effect=graph), \
             mock.patch.object(HubEngine, "_http_text", side_effect=fake_http):
            out = engine.refresh_metrics("babyhalo-pro", probe_live=True)
        ch = out["cluster_canales"]
        self.assertEqual(ch["youtube_shorts"]["videos_recientes"][0]["vistas"], 1234)
        self.assertEqual(ch["youtube_shorts"]["seguidores"], 12)
        ig_new = ch["instagram_reels"]["videos_recientes"][0]
        self.assertEqual(ig_new["comentarios_texto"][0]["texto"], "How much?")
        self.assertEqual(ch["instagram_reels"]["seguidores"], 55)
        saved = json.loads((Path(tmp) / "negocios.json").read_text(encoding="utf-8"))
        saved_b = [b for b in saved["businesses"] if b["id"] == "babyhalo-pro"][0]
        self.assertTrue(saved_b["cluster_canales"]["facebook_reels"]["videos_recientes"])

        report = aa.product_report(out)
        self.assertIn("Último video", report)
        self.assertIn("How much?", report)
        self.assertEqual(aa.find_business(saved, "babyhalo")["id"], "babyhalo-pro")


class TestIndexHasProductView(unittest.TestCase):
    def test_modal_and_card_hooks_present(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for needle in ('id="videosModal"', "data-vcard=", "data-videos=", "function openVideosModal", "ÚLTIMO VIDEO SUBIDO", "Abrir en "):
            self.assertIn(needle, html)


if __name__ == "__main__":
    unittest.main()
