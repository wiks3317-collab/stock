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
        # 分片只在 session 模式生效：非 session 即使環境有 SHARD_* 也一律不分片。
        with mock.patch.dict(os.environ, {"SHARD_INDEX": "1", "SHARD_COUNT": "3"}):
            self.assertEqual(fd._shard(), (0, 1, "live.json"))
            with mock.patch.object(fd, "_IN_SESSION", True):
                self.assertEqual(fd._shard(), (1, 3, "live-1.json"))
        codes = [str(1000 + i) for i in range(300)]
        parts = [[c for c in codes if fd._in_shard("TW", c, i, 3)] for i in range(3)]
        self.assertEqual(sorted(sum(parts, [])), codes)  # 不重不漏
        for p in parts:
            self.assertTrue(60 < len(p) < 140)  # 大致均分

    def test_frontend_merges_shard_files(self):
        # CSP 收緊後前端 JS 在 boot-*.js，連同 index.html 一起檢查
        root = os.path.join(os.path.dirname(__file__), "..")
        html = "".join(open(os.path.join(root, f), encoding="utf-8").read()
                       for f in ["index.html"] + sorted(x for x in os.listdir(root) if x.startswith("boot-") and x.endswith(".js")))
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
        root = os.path.join(os.path.dirname(__file__), "..")
        html = "".join(open(os.path.join(root, f), encoding="utf-8").read()
                       for f in ["index.html"] + sorted(x for x in os.listdir(root) if x.startswith("boot-") and x.endswith(".js")))
        self.assertIn("getJSON(f,5e3)", html)
        self.assertIn("10 個 tick × 1 秒 = 10 秒", html)
        self.assertIn("x.ft<UT", html)


class TestFugle(unittest.TestCase):
    def setUp(self):
        self.old = dict(fd._FUGLE)
        fd._FUGLE.update({"calls": [], "prio_cursor": 0, "extra_cursor": 0, "disabled_until": 0.0})

    def tearDown(self):
        fd._FUGLE.clear(); fd._FUGLE.update(self.old)

    def _fake_urlopen(self, seen, status=None):
        class Resp:
            def __init__(self, body):
                self.body = body
            def read(self):
                return self.body
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
        def fake(req, timeout=None):
            code = req.full_url.rsplit("/", 1)[1]
            seen.append((code, req.headers.get("X-api-key")))
            if status:
                raise fd.urllib.error.HTTPError(req.full_url, status, "err", {}, None)
            body = {"date": "2026-12-21", "symbol": code, "openPrice": 9, "highPrice": 11,
                    "lowPrice": 8, "closePrice": 10, "previousClose": 9.5,
                    "total": {"tradeVolume": 123}}
            return Resp(json.dumps(body).encode())
        return fake

    def test_no_key_is_noop(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(fd.fugle_quotes(["2330"], "2026-12-21 10:20:00"), {})

    def test_priority_first_budget_and_parse(self):
        seen = []
        env = {"FUGLE_API_KEY": "test-key", "FUGLE_PER_ROUND": "3", "FUGLE_PER_MIN": "55"}
        codes = ["9001", "9002", "9003", "2330", "2317"]
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(fd.urllib.request, "urlopen", self._fake_urlopen(seen)):
            out = fd.fugle_quotes(codes, "2026-12-21 10:20:00", priority=["2330", "2317"])
        self.assertEqual(sorted(out), ["2317", "2330", "9001"])   # 精選缺口優先，額外只補剩餘名額
        self.assertTrue(all(k == "test-key" for _, k in seen))    # 金鑰走 X-API-KEY header
        self.assertEqual(out["2330"], {"t": "2026-12-21", "o": 9, "h": 11, "l": 8, "p": 10,
                                       "v": 123, "pc": 9.5, "ft": "2026-12-21 10:20:00"})

    def test_minute_budget_caps_calls(self):
        seen = []
        env = {"FUGLE_API_KEY": "k", "FUGLE_PER_ROUND": "30", "FUGLE_PER_MIN": "2"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(fd.urllib.request, "urlopen", self._fake_urlopen(seen)):
            out = fd.fugle_quotes(["2330", "2317", "2454"], "2026-12-21 10:20:00")
            self.assertEqual(len(out), 2)                          # 每分鐘額度先到
            self.assertEqual(fd.fugle_quotes(["2454"], "2026-12-21 10:20:30"), {})  # 視窗內不再打
        self.assertEqual(len(seen), 2)

    def test_default_per_round_is_40(self):
        seen = []
        codes = [str(1000 + i) for i in range(50)]
        with mock.patch.dict(os.environ, {"FUGLE_API_KEY": "k"}, clear=True), \
                mock.patch.object(fd.urllib.request, "urlopen", self._fake_urlopen(seen)):
            out = fd.fugle_quotes(codes, "2026-12-21 10:20:00")
        self.assertEqual(len(out), 40)   # 預設每輪上限 40（滾動一分鐘 55 不變）

    def test_401_disables_for_session(self):
        seen = []
        env = {"FUGLE_API_KEY": "bad"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(fd.urllib.request, "urlopen", self._fake_urlopen(seen, status=401)):
            self.assertEqual(fd.fugle_quotes(["2330"], "2026-12-21 10:20:00"), {})
            self.assertEqual(fd.fugle_quotes(["2317"], "2026-12-21 10:21:00"), {})
        self.assertEqual(len(seen), 1)   # 停用後不再打


class TestLiveThreeSources(unittest.TestCase):
    def setUp(self):
        self.old_mis = dict(fd._MIS); self.old_out = fd.OUT
        fd.OUT = tempfile.mkdtemp()

    def tearDown(self):
        fd._MIS.clear(); fd._MIS.update(self.old_mis); fd.OUT = self.old_out

    def _run_live(self, bad, tick):
        fd._MIS.update({"bad": bad, "tick": tick, "cookie": False, "extra_cursor": 0, "prio_cursor": 0})
        curated = [("TW", "2330", "台積電"), ("TW", "2317", "鴻海"), ("TW", "2454", "聯發科")]
        rec = {"t": "2026-12-21", "o": 9, "h": 11, "l": 8, "p": 10, "v": 1, "pc": 9.5, "ft": "x"}
        calls = {}
        def fake_fugle(missing, ft, priority=()):
            calls["fugle_missing"] = list(missing); calls["fugle_prio"] = list(priority)
            return {"2317": dict(rec)} if "2317" in missing else {}
        def fake_yf(hot, cold, ft):
            calls["yf_hot"] = [c for _, c, _ in hot]; calls["yf_cold"] = [c for _, c, _ in cold]
            return {}
        with mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch.object(fd, "symbols", lambda: curated), \
                mock.patch.object(fd, "extra_symbols", lambda: [("TW", "9001", "x")]), \
                mock.patch.object(fd, "mis_quotes", side_effect=RuntimeError("timeout")) as mis, \
                mock.patch.object(fd, "fugle_quotes", fake_fugle), \
                mock.patch.object(fd, "yf_rotate", fake_yf), \
                mock.patch.object(fd, "write", lambda *a, **k: None):
            fd.live("TW")
        calls["mis_called"] = mis.called
        return calls

    def test_mis_probe_every_10_rounds_after_3_failures(self):
        self.assertFalse(self._run_live(bad=3, tick=4)["mis_called"])   # tick 變 5，非 10 倍數：略過探測
        self.assertTrue(self._run_live(bad=3, tick=9)["mis_called"])    # tick 變 10：探測一次

    def test_yahoo_rest_excludes_fugle_got(self):
        calls = self._run_live(bad=0, tick=0)
        self.assertEqual(calls["fugle_prio"], ["2330", "2317", "2454"])
        self.assertNotIn("2317", calls["yf_hot"])   # Fugle 已取得的不重複抓
        self.assertEqual(calls["yf_hot"], ["2330", "2454"])
        self.assertEqual(calls["yf_cold"], ["9001"])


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


class TestShardGuards(unittest.TestCase):
    """止血：非 session 不分片、美股 session 分片、接力只 shard 0（全 mock、不連網）。"""

    def setUp(self):
        self.old_out = fd.OUT
        fd.OUT = tempfile.mkdtemp()
        fd.WRITTEN.clear()

    def tearDown(self):
        fd.OUT = self.old_out
        fd.WRITTEN.clear()

    def test_non_session_skip_only_nonzero_shard(self):
        with mock.patch.dict(os.environ, {"SHARD_INDEX": "2", "SHARD_COUNT": "3"}, clear=True):
            for mode in ("daily", "universe", "live", "history", "symbols", "markets"):
                self.assertTrue(fd._non_session_skip(mode), mode)
            self.assertFalse(fd._non_session_skip("session"))  # session 本來就要分片
        with mock.patch.dict(os.environ, {"SHARD_INDEX": "0", "SHARD_COUNT": "3"}, clear=True):
            self.assertFalse(fd._non_session_skip("daily"))     # shard 0 完整執行
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(fd._non_session_skip("daily"))     # 未分片行為不變

    def test_main_non_session_nonzero_shard_does_nothing(self):
        env = {"SHARD_INDEX": "1", "SHARD_COUNT": "3", "PUB_REMOTE": "x"}
        fd.WRITTEN.append("universe.json")  # 即使有待發佈檔案也不能 publish
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(fd, "daily") as daily, \
                mock.patch.object(fd, "sync_watchlist") as sync, \
                mock.patch.object(fd, "publish") as publish:
            self.assertEqual(fd.main(["daily"]), 0)
        daily.assert_not_called()
        sync.assert_not_called()
        publish.assert_not_called()

    def test_main_non_session_shard0_runs_unsharded_and_publishes(self):
        env = {"SHARD_INDEX": "0", "SHARD_COUNT": "3", "PUB_REMOTE": "x"}
        seen = {}

        def fake_daily():
            seen["shard"] = fd._shard()  # 非 session：忽略 SHARD_COUNT，抓完整名單寫 live.json
            fd.WRITTEN.append("history.json")

        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(fd, "daily", fake_daily), \
                mock.patch.object(fd, "sync_watchlist") as sync, \
                mock.patch.object(fd, "publish") as publish:
            self.assertEqual(fd.main(["daily"]), 0)
        sync.assert_called_once()
        self.assertEqual(seen["shard"], (0, 1, "live.json"))
        publish.assert_called_once_with("history.json")  # lease 發佈照常

    def test_us_session_shard_filters_curated_and_extra(self):
        curated = [("US", f"SYM{i:03d}", f"s{i}") for i in range(90)]
        extra = [("US", f"EXT{i:03d}", f"e{i}") for i in range(60)]
        picks = {}
        for shard in range(3):
            env = {"SHARD_INDEX": str(shard), "SHARD_COUNT": "3"}
            with mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(fd, "_IN_SESSION", True), \
                    mock.patch.object(fd, "symbols", lambda: curated), \
                    mock.patch.object(fd, "extra_symbols", lambda: extra), \
                    mock.patch.object(fd, "fetch", lambda period, pick=None: picks.__setitem__(shard, list(pick)) or {}), \
                    mock.patch.object(fd, "write", lambda *a, **k: None):
                fd.live("US")
        all_codes = [c for _, c, _ in curated + extra]
        picked = [[c for _, c, _ in picks[i]] for i in range(3)]
        self.assertEqual(sorted(sum(picked, [])), sorted(all_codes))  # 精選＋extra 不重不漏
        for i, part in enumerate(picked):
            self.assertTrue(0 < len(part) < len(all_codes))            # 每片只抓自己那份，不是全部
            self.assertTrue(all(fd._in_shard("US", c, i, 3) for c in part))

    def test_relay_only_shard0_dispatches(self):
        for shard, expected in ((0, "again=true"), (1, "again=false"), (2, "again=false")):
            out_file = os.path.join(fd.OUT, f"github_output_{shard}")
            env = {"SHARD_INDEX": str(shard), "SHARD_COUNT": "3", "GITHUB_OUTPUT": out_file}
            with mock.patch.dict(os.environ, env, clear=True):
                fd._out(True)  # session 超時、盤還沒收
            with open(out_file, encoding="utf-8") as f:
                self.assertEqual(f.read().strip(), expected, f"shard {shard}")
        # 未分片（單 session）接力行為不變；休市結束不接力。
        out_file = os.path.join(fd.OUT, "github_output_single")
        with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": out_file}, clear=True):
            fd._out(True)
            fd._out(False)
        with open(out_file, encoding="utf-8") as f:
            self.assertEqual(f.read().splitlines(), ["again=true", "again=false"])


if __name__ == "__main__":
    unittest.main()
