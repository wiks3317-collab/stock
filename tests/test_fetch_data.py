"""fetch_data.py 純函數單元測試（不連網）。
pandas/yfinance 以 stub 取代，讓 CI 不需安裝套件即可跑：
  python3 -m unittest discover -s tests
（掛進 CI 需改 .github/workflows/ci.yml，見工作區 workflow 說明檔。）"""
import datetime as dt
import json
import os
import re
import sys
import tempfile
import time
import types
import urllib.parse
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


class TestLiveFrequency(unittest.TestCase):
    def setUp(self):
        self.old_mis = dict(fd._MIS)
        fd._MIS.update({"bad": 0, "tick": 1, "cookie": False, "extra_cursor": 0, "prio_cursor": 0})

    def tearDown(self):
        fd._MIS.clear(); fd._MIS.update(self.old_mis)

    def _fake_mis(self, calls, empty_first=False, fail=False):
        state = {"n": 0}
        def fake_get(op, url):
            state["n"] += 1
            q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["ex_ch"][0]
            codes = [x.split("_", 1)[1].split(".", 1)[0] for x in q.split("|")]
            calls.append(codes)
            if fail:
                raise OSError("blocked")
            if empty_first and state["n"] == 1:
                return {"msgArray": [], "rtmessage": "throttled"}
            return {"msgArray": [{"c": c, "z": "10", "o": "9", "h": "11", "l": "8",
                                  "y": "9.5", "v": "123", "d": "20261221"} for c in codes]}
        return fake_get

    def test_mis_priority_first_and_extra_rotates(self):
        calls = []
        codes = ["9001", "9002", "9003", "9004", "9005", "9006", "2330"]
        with mock.patch.object(fd, "tw_kinds", lambda: {c: "L" for c in codes}), \
                mock.patch.object(fd, "_mis_get", self._fake_mis(calls)), \
                mock.patch.object(fd.time, "sleep", lambda s: None):
            out = fd.mis_quotes(codes, "2026-12-21 10:20:00", chunk=2, priority=["2330"] )
            self.assertEqual(calls, [["2330"], ["9001", "9002"], ["9003", "9004"], ["9005", "9006"]])
            self.assertEqual(out["2330"]["p"], 10)
            calls.clear()
            fd.mis_quotes(codes, "2026-12-21 10:20:30", chunk=2, priority=["2330"] )
            # 精選仍第一；extra 起點往後移一批，上一輪尾段不再永遠排最後。
            self.assertEqual(calls, [["2330"], ["9003", "9004"], ["9005", "9006"], ["9001", "9002"]])

    def test_mis_empty_batch_stops_without_retry(self):
        calls = []
        codes = ["2330", "9001", "9002"]
        with mock.patch.object(fd, "tw_kinds", lambda: {c: "L" for c in codes}), \
                mock.patch.object(fd, "_mis_get", self._fake_mis(calls, empty_first=True)), \
                mock.patch.object(fd.time, "sleep", lambda s: None):
            with self.assertRaises(RuntimeError):  # 第一批就空且無任何資料 → 整輪失敗走 Yahoo
                fd.mis_quotes(codes, "2026-12-21 10:20:00", chunk=1, priority=["2330"])
        self.assertEqual(calls, [["2330"]])  # 不重試、不打後續批次

    def test_mis_failure_midway_keeps_got_and_stops(self):
        calls = []
        codes = ["2330", "9001", "9002", "9003"]
        state = {"n": 0}
        base = self._fake_mis(calls)
        def flaky(op, url):
            state["n"] += 1
            if state["n"] == 2:
                q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["ex_ch"][0]
                calls.append([x.split("_", 1)[1].split(".")[0] for x in q.split("|")])
                raise TimeoutError("throttled")
            return base(op, url)
        with mock.patch.object(fd, "tw_kinds", lambda: {c: "L" for c in codes}), \
                mock.patch.object(fd, "_mis_get", flaky), \
                mock.patch.object(fd.time, "sleep", lambda s: None):
            out = fd.mis_quotes(codes, "2026-12-21 10:20:00", chunk=1, priority=["2330"])
        self.assertEqual(list(out), ["2330"])  # 保留已取得
        self.assertEqual(len(calls), 2)  # 第二批失敗即停，9002/9003 不打

    def test_mis_all_fail_raises_and_stops_early(self):
        calls = []
        codes = [str(9000 + i) for i in range(8)]
        with mock.patch.object(fd, "tw_kinds", lambda: {c: "L" for c in codes}), \
                mock.patch.object(fd, "_mis_get", self._fake_mis(calls, fail=True)), \
                mock.patch.object(fd.time, "sleep", lambda s: None):
            with self.assertRaises(RuntimeError):
                fd.mis_quotes(codes, "2026-12-21 10:20:00", chunk=2)
        self.assertEqual(len(calls), 1)  # 第一批失敗就停

    def test_shard_split_is_stable_and_complete(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(fd._shard(), (0, 1, "live.json"))
        with mock.patch.dict(os.environ, {"SHARD_INDEX": "1", "SHARD_COUNT": "3"}):
            self.assertEqual(fd._shard(), (1, 3, "live-1.json"))
        codes = [str(1000 + i) for i in range(300)]
        parts = [[c for c in codes if fd._in_shard("TW", c, i, 3)] for i in range(3)]
        self.assertEqual(sorted(sum(parts, [])), codes)  # 不重不漏
        for p in parts:
            self.assertTrue(60 < len(p) < 140)  # 大致均分

    def test_frontend_merges_shard_files(self):
        html = open(os.path.join(os.path.dirname(__file__), "..", "index.html"), encoding="utf-8").read()
        for needle in ("'live-0.json','live-1.json','live-2.json'", "SHARD_RETRY", "d.data[k].ft"):
            self.assertIn(needle, html)

    def test_live_interval_default_and_cap(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(fd._live_interval(), 30)
        with mock.patch.dict(os.environ, {"LIVE_INTERVAL": "60"}):
            self.assertEqual(fd._live_interval(), 30)  # 既有 workflow 的 60 被上限擋住，不需改 workflow
        with mock.patch.dict(os.environ, {"LIVE_INTERVAL": "15"}):
            self.assertEqual(fd._live_interval(), 15)
        with mock.patch.dict(os.environ, {"LIVE_INTERVAL": "bad"}):
            self.assertEqual(fd._live_interval(), 30)

    def test_write_updated_has_seconds_and_age_reads_both(self):
        tmp = tempfile.mkdtemp(); old_out = fd.OUT; fd.OUT = tmp
        try:
            fd.write("live.json", {"TW2330": {"p": 1}}, merge=False)
            with open(os.path.join(tmp, "live.json"), encoding="utf-8") as f:
                updated = json.load(f)["updated"]
            self.assertRegex(updated, r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
            self.assertLess(fd._age_min("live.json"), 1)
            old = (dt.datetime.now(fd.TZ) - dt.timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M")
            with open(os.path.join(tmp, "live.json"), "w", encoding="utf-8") as f:
                json.dump({"updated": old, "data": {}}, f)
            self.assertGreater(fd._age_min("live.json"), 1)
        finally:
            fd.OUT = old_out

    def test_frontend_poll_and_cache_bucket(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("getJSON(f,5e3)", html)
        self.assertIn("10 個 tick × 1 秒 = 10 秒", html)
        self.assertIn("x.ft<UT", html)


class TestPublishBaseCache(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.out = os.path.join(self.tmp, "out"); self.pub = os.path.join(self.tmp, "pub")
        os.makedirs(self.out); os.makedirs(self.pub)
        with open(os.path.join(self.out, "live.json"), "w", encoding="utf-8") as f:
            f.write("{}")
        self.old_out, self.old_pub = fd.OUT, dict(fd.PUB)
        fd.OUT = self.out
        fd.PUB.clear(); fd.PUB.update({"dir": self.pub, "base": "base-old"})

    def tearDown(self):
        fd.OUT = self.old_out
        fd.PUB.clear(); fd.PUB.update(self.old_pub)

    def test_publish_reuses_base_and_refetches_only_after_lease_failure(self):
        calls, heads, pushes = [], iter(["head-1", "head-2"]), iter([0, 1, 0])

        class Res:
            def __init__(self, rc=0, stdout=""):
                self.returncode, self.stdout = rc, stdout

        def fake_git(d, *a, check=True):
            calls.append(a)
            if a[:2] == ("rev-parse", "FETCH_HEAD"):
                return Res(stdout="base-fetched\n")
            if a[:2] == ("rev-parse", "HEAD"):
                return Res(stdout=next(heads) + "\n")
            if a[0] == "diff":
                return Res(rc=1)
            if a[0] == "push":
                return Res(rc=next(pushes))
            return Res()

        with mock.patch.object(fd, "_git", fake_git), \
                mock.patch.object(fd.time, "sleep", lambda s: None):
            fd.publish()
            self.assertNotIn("fetch", [a[0] for a in calls])  # 快取 base：不 fetch
            self.assertIn("--force-with-lease=data:base-old", calls[-2])
            self.assertEqual(fd.PUB["base"], "head-1")

            calls.clear()
            fd.publish()  # 第一次 push lease 失敗 → 清快取、fetch、再以 fetched base 重試
            self.assertEqual([a[0] for a in calls].count("fetch"), 1)
            leases = [x for a in calls for x in a if x.startswith("--force-with-lease=")]
            self.assertEqual(leases, ["--force-with-lease=data:head-1",
                                      "--force-with-lease=data:base-fetched"])
            self.assertEqual(fd.PUB["base"], "head-2")


if __name__ == "__main__":
    unittest.main()
