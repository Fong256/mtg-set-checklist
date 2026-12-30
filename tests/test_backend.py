"""Offline unit tests for merging, persistence, sync fallbacks and the local server."""

from __future__ import annotations

import json
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from app.backend import Backend, resource_root
from app.data_merge import merge_sets
from app.server import FALLBACK_ICON, LocalServer


def sf(code, name, date="2024-01-01", type_="expansion", parent=None, zh=None):
    return {
        "code": code,
        "name": name,
        "released_at": date,
        "set_type": type_,
        "parent_set_code": parent,
        "card_count": 10,
        "digital": False,
        "icon_svg_uri": f"https://example.invalid/{code}.svg",
        **({"translated_name": zh} if zh is not None else {}),
    }


class MergeTests(unittest.TestCase):
    def test_both_sources_merge_names_and_parents(self):
        scry = [sf("aaa", "Alpha Set"), sf("aac", "Alpha Commander", type_="commander", parent="aaa")]
        mtg = [
            sf("aaa", "Alpha Set", zh="阿尔法"),
            sf("aac", "Alpha Commander", type_="commander", zh="阿尔法指挥官"),
        ]
        out = {s["code"]: s for s in merge_sets(scry, mtg)}
        self.assertEqual(len(out), 2)
        self.assertEqual(out["aaa"]["name_zh"], "阿尔法")
        self.assertEqual(out["aac"]["parent"], "aaa")
        self.assertEqual(out["aac"]["set_type"], "commander")

    def test_mtgch_parent_is_used_when_scryfall_has_none(self):
        scry = [sf("aaa", "Alpha Set"), sf("c20", "Commander 2020", type_="commander", parent=None)]
        mtg = [sf("aaa", "Alpha Set", zh="阿尔法"), sf("c20", "Commander 2020", type_="commander", parent="aaa")]
        out = {s["code"]: s for s in merge_sets(scry, mtg)}
        self.assertEqual(out["c20"]["parent"], "aaa")

    def test_scryfall_only_keeps_prior_chinese_and_parent(self):
        prior = [
            {"code": "aaa", "name": "Alpha Set", "name_zh": "阿尔法", "released_at": "2024-01-01",
             "set_type": "expansion", "parent": None, "card_count": 10, "digital": False, "icon_uri": ""},
            {"code": "new", "name": "Brand New", "name_zh": "", "released_at": "2026-12-20",
             "set_type": "expansion", "parent": None, "card_count": 5, "digital": False, "icon_uri": ""},
        ]
        fresh_scry = [sf("aaa", "Alpha Set (renamed)")]
        out = {s["code"]: s for s in merge_sets(fresh_scry, None, prior=prior)}
        self.assertEqual(set(out), {"aaa"})
        self.assertEqual(out["aaa"]["name"], "Alpha Set (renamed)")
        self.assertEqual(out["aaa"]["name_zh"], "阿尔法")

    def test_mtgch_only_works_when_scryfall_is_down(self):
        fresh_mtg = [sf("aaa", "Alpha Set", zh="阿尔法"), sf("bbb", "Beta", parent="aaa", zh="贝塔")]
        out = {s["code"]: s for s in merge_sets(None, fresh_mtg)}
        self.assertEqual(out["aaa"]["name_zh"], "阿尔法")
        self.assertEqual(out["bbb"]["parent"], "aaa")
        self.assertEqual(out["aaa"]["set_type"], "expansion")

    def test_invalid_parents_and_cycles_are_broken(self):
        scry = [
            sf("a", "A", parent="missing"),
            sf("b", "B", parent="c"),
            sf("c", "C", parent="b"),
            sf("d", "D", parent="d"),
        ]
        out = {s["code"]: s for s in merge_sets(scry, [])}
        self.assertIsNone(out["a"]["parent"])
        self.assertIsNone(out["d"]["parent"])
        # At least one link of the b<->c cycle must be cut so the graph is acyclic.
        parents = {s["parent"] for s in out.values()}
        self.assertFalse(out["b"]["parent"] == "c" and out["c"]["parent"] == "b")
        self.assertTrue(parents <= {None, "b", "c"})


class SnapshotTests(unittest.TestCase):
    def test_bundled_snapshot_is_complete_and_acyclic(self):
        root = resource_root()
        data = json.loads((root / "data" / "sets_snapshot.json").read_text("utf-8"))
        sets = data["sets"]
        by_code = {s["code"]: s for s in sets}
        self.assertGreaterEqual(len(sets), 1000)
        for s in sets:
            self.assertRegex(s["released_at"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertTrue(s["name"])
            parent = s.get("parent")
            if parent:
                self.assertIn(parent, by_code)
                self.assertNotEqual(parent, s["code"])
                # walk to the root, must terminate
                seen = set()
                cur = parent
                while cur:
                    self.assertNotIn(cur, seen)
                    seen.add(cur)
                    cur = by_code[cur].get("parent")
            icon = root / "web" / "icons" / f"set_{s['code']}.svg"
            self.assertTrue(icon.is_file(), f"missing icon for {s['code']}")

        lci = by_code["lci"]
        self.assertEqual(lci["name_zh"], "依夏兰迷窟")
        lci_children = {s["code"] for s in sets if s.get("parent") == "lci"}
        self.assertTrue({"lcc", "rex", "plci"}.issubset(lci_children))
        # mtgch-only parent links are preserved as a fallback
        self.assertEqual(by_code["c20"]["parent"], "iko")
        self.assertEqual(by_code["c21"]["parent"], "stx")


class BackendTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name)
        self.backend = Backend(data_dir=self.data_dir)

    def tearDown(self):
        self._tmp.cleanup()

    def test_bootstrap_uses_bundled_snapshot(self):
        boot = self.backend.bootstrap()
        self.assertTrue(boot["ok"])
        self.assertIn("sets", boot)
        self.assertGreaterEqual(len(boot["sets"]), 1000)
        self.assertEqual(boot["sync"]["origin"], "bundled")
        self.assertTrue(boot["settings"]["pinned"])

    def test_save_checks_ignores_stale_sequences_and_persists(self):
        r1 = self.backend.save_checks({"lci": "2026-01-01T00:00:00+08:00", "bad code!": "x"}, seq=5)
        self.assertTrue(r1["ok"])
        self.assertEqual(r1["count"], 1)
        # stale sequence must not overwrite newer state
        r2 = self.backend.save_checks({}, seq=4)
        self.assertTrue(r2.get("stale"))
        self.assertEqual(self.backend.bootstrap()["checks"], {"lci": "2026-01-01T00:00:00+08:00"})
        # newer sequence overwrites
        r3 = self.backend.save_checks({"lci": True, "lcc": "2026-02-02T00:00:00+08:00"}, seq=6)
        self.assertEqual(r3["count"], 2)

        reloaded = Backend(data_dir=self.data_dir)
        checks = reloaded.bootstrap()["checks"]
        self.assertIn("lci", checks)
        self.assertEqual(checks["lcc"], "2026-02-02T00:00:00+08:00")

    def test_settings_persist(self):
        self.backend.set_pinned(False)
        self.backend.set_theme("light")
        self.backend.schedule_window_position_save(123, 234)
        time.sleep(0.8)  # position saves are debounced by 0.6s
        reloaded = Backend(data_dir=self.data_dir)
        boot = reloaded.bootstrap()
        self.assertFalse(boot["settings"]["pinned"])
        self.assertEqual(boot["settings"]["theme"], "light")
        self.assertEqual(reloaded.state["settings"]["window"], {"x": 123, "y": 234})

    def test_pending_marks_persist_and_done_wins_overlap(self):
        res = self.backend.save_checks(
            {"lci": "2026-01-01T00:00:00+08:00"},
            {"lcc": "2026-01-02T00:00:00+08:00", "lci": "2026-01-03T00:00:00+08:00", "bad code!": True},
            seq=1,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["pending"], 1)

        reloaded = Backend(data_dir=self.data_dir)
        boot = reloaded.bootstrap()
        self.assertIn("lci", boot["checks"])
        self.assertEqual(boot["pending"], {"lcc": "2026-01-02T00:00:00+08:00"})

        # stale sequence must not overwrite newer pending/checks state
        reloaded.save_checks({}, {"lcc": "2026-02-01T00:00:00+08:00"}, seq=2)
        stale2 = reloaded.save_checks({"lci": True}, {}, seq=1)
        self.assertTrue(stale2.get("stale"))
        boot2 = Backend(data_dir=self.data_dir).bootstrap()
        self.assertEqual(boot2["checks"], {})
        self.assertEqual(boot2["pending"], {"lcc": "2026-02-01T00:00:00+08:00"})

    def test_bootstrap_resets_save_sequence_for_reloaded_pages(self):
        self.backend.save_checks({"lci": True}, {}, seq=30)
        self.backend.bootstrap()  # simulates a page reload starting a new session
        res = self.backend.save_checks({}, {"lcc": True}, seq=1)
        self.assertFalse(res.get("stale"))
        self.assertEqual(res["count"], 0)
        self.assertEqual(res["pending"], 1)

    def test_excluded_types_are_validated_and_persisted(self):
        res = self.backend.set_excluded_types(["token", "bogus", "memorabilia", "alchemy", "token"])
        self.assertEqual(res, ["token", "memorabilia", "alchemy"])
        boot = Backend(data_dir=self.data_dir).bootstrap()
        self.assertEqual(boot["settings"]["excluded_types"], ["token", "memorabilia", "alchemy"])
        self.backend.set_excluded_types([])
        boot2 = Backend(data_dir=self.data_dir).bootstrap()
        self.assertEqual(boot2["settings"]["excluded_types"], [])

    def test_digital_filter_is_allowed_in_exclusions(self):
        res = self.backend.set_excluded_types(["digital", "token", "unknown"])
        self.assertEqual(res, ["token", "digital"])
        boot = Backend(data_dir=self.data_dir).bootstrap()
        self.assertEqual(boot["settings"]["excluded_types"], ["token", "digital"])

    def test_old_state_without_pending_or_exclusions_loads(self):
        (self.data_dir / "state.json").write_text(
            json.dumps({"schema": 1, "checks": {"lci": "2026-01-01T00:00:00+08:00"},
                        "settings": {"pinned": True, "theme": "dark"}}),
            encoding="utf-8",
        )
        boot = Backend(data_dir=self.data_dir).bootstrap()
        self.assertEqual(boot["checks"], {"lci": "2026-01-01T00:00:00+08:00"})
        self.assertEqual(boot["pending"], {})
        self.assertEqual(boot["settings"]["excluded_types"], [])

    def test_sync_success_merges_cache_and_reports_new_sets(self):
        fresh_sf = [sf("tst", "Test Set", date="2026-12-20")]
        fresh_mc = [sf("tst", "Test Set", date="2026-12-20", zh="测试系列")]
        with mock.patch.object(self.backend, "_fetch_scryfall", return_value=(fresh_sf, None)), \
             mock.patch.object(self.backend, "_fetch_mtgch", return_value=(fresh_mc, None)):
            res = self.backend.sync_now()
        self.assertTrue(res["ok"])
        self.assertFalse(res["partial"])
        self.assertEqual([s["code"] for s in res["sets"]], ["tst"])
        self.assertEqual(res["sets"][0]["name_zh"], "测试系列")
        self.assertIn("tst", res["added"])
        self.assertTrue((self.data_dir / "sets_cache.json").is_file())

        # A new instance prefers the newer cache over the bundled snapshot.
        again = Backend(data_dir=self.data_dir)
        boot = again.bootstrap()
        self.assertEqual(boot["sync"]["origin"], "cache")
        self.assertEqual([s["code"] for s in boot["sets"]], ["tst"])

    def test_sync_partial_failure_still_updates(self):
        fresh_sf = [sf("tst", "Test Set", date="2026-12-20")]
        with mock.patch.object(self.backend, "_fetch_scryfall", return_value=(fresh_sf, None)), \
             mock.patch.object(self.backend, "_fetch_mtgch", return_value=(None, "服务返回 HTTP 500")):
            res = self.backend.sync_now()
        self.assertTrue(res["ok"])
        self.assertTrue(res["partial"])
        self.assertEqual(res["sets"][0]["name_zh"], "")
        self.assertIn("error", res["sources"]["mtgch"])

    def test_sync_total_failure_keeps_existing_data(self):
        before = self.backend.bootstrap()["sets"]
        with mock.patch.object(self.backend, "_fetch_scryfall", return_value=(None, "连接超时")), \
             mock.patch.object(self.backend, "_fetch_mtgch", return_value=(None, "连接超时")):
            res = self.backend.sync_now()
        self.assertFalse(res["ok"])
        self.assertIn("网络", res["error"])
        self.assertEqual(len(self.backend.bootstrap()["sets"]), len(before))
        self.assertTrue(self.backend.bootstrap()["sync"]["last_error"])

    def test_corrupt_cache_falls_back_to_bundle(self):
        (self.data_dir / "sets_cache.json").write_text("{not json", encoding="utf-8")
        b = Backend(data_dir=self.data_dir)
        boot = b.bootstrap()
        self.assertEqual(boot["sync"]["origin"], "bundled")
        self.assertGreaterEqual(len(boot["sets"]), 1000)


class LocalServerTests(unittest.TestCase):
    def test_static_and_icon_fallback(self):
        web = resource_root() / "web"
        srv = LocalServer(web, extra_icons_dir=None)
        srv.start()
        try:
            with urllib.request.urlopen(srv.url, timeout=5) as r:
                html = r.read().decode("utf-8")
            self.assertIn("万智牌上传清单", html)
            with urllib.request.urlopen(srv.url.replace("index.html", "icons/set_lci.svg"), timeout=5) as r:
                self.assertIn(b"<svg", r.read())
            # Unknown set -> generated fallback icon instead of a 404
            with urllib.request.urlopen(srv.url.replace("index.html", "icons/set_zzz999.svg"), timeout=5) as r:
                self.assertEqual(r.read().decode("utf-8"), FALLBACK_ICON)
        finally:
            srv.stop()


if __name__ == "__main__":
    unittest.main()
