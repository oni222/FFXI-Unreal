"""Tests for check_worker inspection logic."""
import json
import unittest
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_worker


class TestWorker(unittest.TestCase):

    def test_empty_and_malformed_indexes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(check_worker._zone_cache(root), set())
            self.assertEqual(check_worker._builtin_zones(root), set())
            self.assertEqual(check_worker._catalog_zones(root), set())
            self.assertEqual(check_worker._map_pages(root / "Saved"), (0, 0))
            (root / "Saved" / "MapPages").mkdir(parents=True)
            (root / "Saved" / "MapPages" / "pages.json").write_text("{{{", encoding="utf-8")
            self.assertEqual(check_worker._map_pages(root / "Saved"), (0, 0))

    def test_map_pages_exact_match_and_origin_subset(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pages_dir = root / "Saved" / "MapPages"
            pages_dir.mkdir(parents=True)
            (pages_dir / "35010.png").write_bytes(b"")
            (pages_dir / "pages.json").write_text(
                json.dumps({"3501": {}, "35010": {}, "abc": {}, "12x": {}}), encoding="utf-8")
            origins_dir = root / "Content" / "Python"
            origins_dir.mkdir(parents=True)
            (origins_dir / "map_origins.json").write_text(
                json.dumps({"3501": {}}), encoding="utf-8")
            self.assertEqual(check_worker._map_pages(root / "Saved"), (1, 0))
            (pages_dir / "3501.png").write_bytes(b"")
            count, with_origin = check_worker._map_pages(root / "Saved")
            self.assertEqual(count, 2)
            self.assertEqual(with_origin, 1)

    def test_partial_zone_cache_missing_city_obj(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "Saved" / "ZoneCache"
            (cache / "100").mkdir(parents=True)
            (cache / "100" / "ready.json").write_text("{}", encoding="utf-8")
            (cache / "200").mkdir(parents=True)
            (cache / "200" / "City.obj").write_text("", encoding="utf-8")
            self.assertEqual(check_worker._zone_cache(root / "Saved"), set())
            (cache / "200" / "ready.json").write_text("{}", encoding="utf-8")
            self.assertEqual(check_worker._zone_cache(root / "Saved"), {"200"})

    def test_builtin_cache_union_and_unknown_filtered(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Content" / "West").mkdir(parents=True)
            (root / "Content" / "West" / "WestRonfaure.umap").write_text("", encoding="utf-8")
            cache = root / "Saved" / "ZoneCache" / "100"
            cache.mkdir(parents=True)
            (cache / "ready.json").write_text("{}", encoding="utf-8")
            (cache / "City.obj").write_text("", encoding="utf-8")
            (root / "Content" / "Python").mkdir(parents=True)
            (root / "Content" / "Python" / "zones.json").write_text(
                json.dumps({"100": {}, "999": {}}), encoding="utf-8")
            unknown = cache.parent / "777"
            unknown.mkdir()
            (unknown / "ready.json").touch()
            (unknown / "City.obj").touch()
            report = check_worker.inspect_project(root, root / "Engine")
            self.assertEqual(report["builtin_zones"], ["100"])
            self.assertEqual(report["zone_cache_pairs"], 2)
            self.assertEqual(report["catalog_zones"], 2)
            self.assertEqual(report["catalog_zones_covered"], 1)
            self.assertNotIn(tmp, str(report))

    def test_windows_sdk_too_low_and_valid(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            inc = base / "Windows Kits" / "10" / "Include"
            low = inc / "10.0.19041.0" / "um"
            low.mkdir(parents=True)
            (low / "Windows.h").write_text("", encoding="utf-8")
            with patch.dict("os.environ", {"ProgramFiles(x86)": str(base)}):
                self.assertFalse(check_worker._windows_sdk())
            ok = inc / "10.0.22621.0" / "um"
            ok.mkdir(parents=True)
            (ok / "Windows.h").write_text("", encoding="utf-8")
            with patch.dict("os.environ", {"ProgramFiles(x86)": str(base)}):
                self.assertTrue(check_worker._windows_sdk())


if __name__ == "__main__":
    unittest.main()
