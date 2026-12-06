#!/usr/bin/env python
"""Unit test for task_scores.py page-vs-pooled aggregation."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import task_scores  # noqa: E402


def _write(path: Path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


class TaskScoresAggregationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.result = self.root / "preds_result"
        self.result.mkdir()
        _write(self.result / "preds_result_table_All_per_table_TEDS.json", {
            "en_p1_[0]": {"TEDS": 1.0, "TEDS_structure_only": 1.0},
            "en_p2_[0]": {"TEDS": 0.0, "TEDS_structure_only": 0.0},
            "en_p2_[1]": {"TEDS": 0.0, "TEDS_structure_only": 0.0},
            "en_p3_[0]": {"TEDS": 0.5, "TEDS_structure_only": 0.5},
        })
        _write(self.result / "preds_result_text_block_All_per_page_edit.json", {
            "en_p1": 0.0, "en_p2": 1.0, "en_p3": 0.5, "en_p4": 0.0,
        })
        _write(self.result / "preds_result_display_formula_All_per_sample_CDM.json", {})
        _write(self.result / "preds_result_reading_order_All_per_page_edit.json", {
            "en_p1": 0.0, "en_p2": 1.0, "en_p3": 0.5, "en_p4": 0.0,
        })
        _write(self.result / "preds_result_table_result.json", [
            {"img_id": "en_p1", "is_digit": True},
            {"img_id": "en_p2", "is_digit": True},
            {"img_id": "en_p3", "is_digit": False},
            {"img_id": "en_p4", "is_digit": True},
        ])
        _write(self.result / "preds_result_metric_result.json", {
            "text_block": {"all": {"Edit_dist": {"ALL_page_avg": 0.375, "edit_whole": 0.5}}},
            "reading_order": {"all": {"Edit_dist": {"ALL_page_avg": 0.375, "edit_whole": 0.5}}},
        })
        _write(self.root / "gt.json", [
            {"page_info": {"image_path": f"{p}.png"}} for p in ("en_p1", "en_p2", "en_p3", "en_p4")
        ])

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, out_name, extra=None):
        out = self.root / out_name
        argv = ["--result-dir", str(self.result), "--gt", str(self.root / "gt.json"), "--out", str(out)]
        if extra:
            argv += extra
        rc = task_scores.main(argv)
        self.assertEqual(rc, 0)
        return json.loads(out.read_text(encoding="utf-8"))

    def test_page_level_is_not_pooled(self):
        data = self._run("full.json")
        pop = data["population"]
        self.assertEqual(pop["table_pages"], 3)
        self.assertEqual(pop["table_samples"], 4)
        self.assertAlmostEqual(data["official_page_level"]["table_teds"], 0.5, places=6)
        self.assertAlmostEqual(data["pooled_element_level"]["table_teds"], 0.375, places=6)
        self.assertAlmostEqual(data["official_page_level"]["overall"], 0.625, places=6)
        self.assertAlmostEqual(data["aggregation_delta"]["table_teds_page_minus_pooled"], 0.125, places=6)
        # by-language: p1/p2/p4 are P, p3 is Q
        self.assertAlmostEqual(data["by_language"]["EN"]["table_teds"], 0.5, places=6)
        self.assertAlmostEqual(data["by_split"]["digit"]["table_teds"], 0.5, places=6)
        self.assertAlmostEqual(data["by_split"]["photo"]["table_teds"], 0.5, places=6)

    def test_exclusion_population(self):
        excl = self.root / "exclude.txt"
        excl.write_text("en_p2.png\n", encoding="utf-8")
        data = self._run("default.json", ["--exclude-page-list", str(excl)])
        self.assertEqual(data["population"]["excluded_pages"], 1)
        self.assertEqual(data["population"]["table_pages"], 2)
        self.assertAlmostEqual(data["official_page_level"]["table_teds"], 0.75, places=6)
        self.assertAlmostEqual(data["pooled_element_level"]["table_teds"], 0.75, places=6)
        self.assertAlmostEqual(data["official_page_level"]["overall"], (1.0 + 0.5 + 1.0) / 3.0, places=6)


if __name__ == "__main__":
    unittest.main()