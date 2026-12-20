"""fetch_data.py 純函數單元測試（不連網）。
pandas/yfinance 以 stub 取代，讓 CI 不需安裝套件即可跑：
  python3 -m unittest discover -s tests
（掛進 CI 需改 .github/workflows/ci.yml，見工作區 workflow 說明檔。）"""
import datetime as dt
import json
import os
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

sys.modules.setdefault("pandas", types.ModuleType("pandas"))
sys.modules.setdefault("yfinance", types.ModuleType("yfinance"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import fetch_data as fd


class TestPureFunctions(unittest.TestCase):
    def test_roc_date(self):
        self.assertEqual(fd.roc_date("1140102"), "2025-01-02")
        self.assertEqual(fd.roc_date("114/1/2"), "2025-01-02")
        self.assertEqual(fd.roc_date("114年12月31日"), "2025-12-31")
        self.assertIsNone(fd.roc_date("abc"))

    def test_num_pick_kind(self):
        self.assertEqual(fd.num("1,234.5"), 1234.5)
        self.assertEqual(fd.num("+3"), 3.0)
        self.assertIsNone(fd.num("—"))
        self.assertEqual(fd.pick({"a": "", "b": 2}, "a", "b"), 2)
        self.assertEqual(fd._kind("除權息"), "權息")
        self.assertEqual(fd._kind("除息"), "息")
        self.assertIsNone(fd._kind("其他"))

    def test_bar_date_full_and_legacy(self):
        self.assertEqual(fd._bar_date({"t": "2026-12-19", "ft": "2026-12-20 10:00:00"}),
                         dt.date(2026, 12, 19))
        # 舊 mm-dd：ft 在年初、K 棒在去年底
        self.assertEqual(fd._bar_date({"t": "12-31", "ft": "2026-01-02 10:00:00"}),
                         dt.date(2025, 12, 31))
        self.assertIsNone(fd._bar_date({"t": "bad", "ft": "bad"}))

    def test_guard_dates(self):
        old = [[str(i), "x", "L", "其他", 1, 2, 3, 4, 0, 100, "2026-12-18"] for i in range(60)]
        new = [row[:] for row in old]
        for row in new:
            row[10] = "2026-12-19"
        fd._guard_dates(new, old)  # 內容相同 → 日期維持舊的
        self.assertTrue(all(r[10] == "2026-12-18" for r in new))
        changed = [row[:] for row in old]
        for row in changed:
            row[7] = 99
            row[10] = "2026-12-19"
        fd._guard_dates(changed, old)
        self.assertTrue(all(r[10] == "2026-12-19" for r in changed))

    def test_us_holiday_and_early_close(self):
        self.assertTrue(fd.us_holiday(dt.date(2026, 1, 1)))    # 元旦（週四）
        self.assertTrue(fd.us_holiday(dt.date(2026, 11, 26)))  # 感恩節
        self.assertTrue(fd.us_holiday(dt.date(2026, 4, 3)))    # Good Friday 2026
        self.assertTrue(fd.us_holiday(dt.date(2026, 7, 3)))    # 7/4 週六 → 7/3 補假
        self.assertFalse(fd.us_holiday(dt.date(2026, 12, 21)))
        self.assertTrue(fd.us_early_close(dt.date(2026, 11, 27)))  # 感恩節隔日
        self.assertTrue(fd.us_early_close(dt.date(2026, 12, 24)))  # 平安夜
        self.assertFalse(fd.us_early_close(dt.date(2026, 7, 3)))   # 已是補假日，不是提早收盤

    def test_market_state(self):
        from zoneinfo import ZoneInfo
        ny = ZoneInfo("America/New_York")
        # 感恩節隔日 14:00 已提早收盤
        self.assertEqual(fd.market_state("US", dt.datetime(2026, 11, 27, 14, 0, tzinfo=ny))[0], "closed")
        self.assertEqual(fd.market_state("US", dt.datetime(2026, 11, 27, 10, 0, tzinfo=ny))[0], "open")
        # 假日全天休市
        self.assertEqual(fd.market_state("US", dt.datetime(2026, 11, 26, 10, 0, tzinfo=ny))[0], "closed")
        # 一般交易日
        self.assertEqual(fd.market_state("US", dt.datetime(2026, 12, 21, 10, 0, tzinfo=ny))[0], "open")

    def test_jget_retries(self):
        calls = []

        class Resp:
            def read(self):
                return b'{"ok": 1}'

        def fake_urlopen(req, timeout=None):
            calls.append(1)
            if len(calls) < 3:
                raise OSError("boom")
            return Resp()

        with mock.patch.object(fd.urllib.request, "urlopen", fake_urlopen), \
                mock.patch.object(fd.time, "sleep", lambda s: None):
            self.assertEqual(fd.jget("https://example.invalid/x"), {"ok": 1})
        self.assertEqual(len(calls), 3)


class TestWritePrune(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old_out = fd.OUT
        fd.OUT = self.tmp
        fd.WRITTEN.clear()

    def tearDown(self):
        fd.OUT = self.old_out

    def test_news_age_and_curated_prune(self):
        now = int(time.time())
        data = {
            "TW2330": [{"t": "new", "ts": now}, {"t": "old", "ts": now - 30 * 86400}],
            "TW9999": [{"t": "removed-symbol", "ts": now}],
        }
        with mock.patch.object(fd, "symbols", lambda raw=False: [("TW", "2330", "台積電")]):
            fd.write("news.json", data, merge=False)
        with open(os.path.join(self.tmp, "news.json"), encoding="utf-8") as f:
            saved = json.load(f)["data"]
        self.assertEqual([n["t"] for n in saved["TW2330"]], ["new"])
        self.assertNotIn("TW9999", saved)
        self.assertIn("news.json", fd.WRITTEN)


if __name__ == "__main__":
    unittest.main()
