"""用法：python fetch_data.py history | live | daily | universe | markets | chips | calendar | session <TW|US>
  chips   ：台股上市三大法人買賣超（chips.json）；calendar：除權息預告、財報日、經濟數據日曆（calendar.json）
  markets ：匯率、加密貨幣、全球指數／商品／利率、臺銀牌告、恐懼貪婪指數 → markets.json（由 markets-data.yml 約每 10 分鐘執行）
  session ：盤中常駐模式（取代 Cloud Run）。一次 workflow 跑完整個盤：每 LIVE_INTERVAL 秒（預設 30、有效值上限 30）抓一次即時價量，
            每次直接推到 data 分支的 live.json；休市、假日或快到 6 小時上限時自動結束（必要時由 workflow 接力重啟）
  live    ：只更新即時價量（GitHub Actions 排程約每 5 分鐘；實際可能受 GitHub 排程延遲影響）
  history ：只更新 K 線
  daily   ：K 線 + 股利/公司資訊 + 新聞 + 全市場名單（收盤後每日）
  universe：只更新全市場名單與當日行情（台股上市/上櫃/興櫃/ETF、美股 S&P500+Nasdaq100+ETF）
  symbols ：開盤前只更新「台股名單」（美股名單沿用上次），並把 watchlist.json 同步到 data 分支
精選名單讀 watchlist.json（沒有的話才讀 index.html 內建的 RAW 區塊）；輸出資料夾由環境變數 OUT_DIR 指定（預設 data）。"""
import csv, random, datetime as dt, email.utils, io, json, os, re, sys, time
import shutil, subprocess, tempfile, http.cookiejar
import urllib.parse, urllib.request, xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import yfinance as yf

HTML, OUT = "index.html", os.environ.get("OUT_DIR", "data")
WRITTEN = []  # 本次執行實際寫出的資料檔，發佈時只換這些檔案（lease 發佈，避免覆蓋其他流程剛更新的檔案）
TZ = dt.timezone(dt.timedelta(hours=8))

WATCHLIST = os.path.join(os.path.dirname(HTML), "watchlist.json")

def _wl_items():
    """精選名單 → [(市場, 代號, 名稱)]。優先讀 watchlist.json；沒有或讀不了，才解析 index.html 內建的 RAW。"""
    out = []
    try:
        wl = json.load(open(WATCHLIST, encoding="utf-8"))
        for mkt in ("TW", "US"):
            for subs in (wl.get(mkt) or {}).values():
                for items in subs.values():
                    for item in (items.split(",") if isinstance(items, str) else items):
                        parts = str(item).strip().split(" ", 1)
                        if parts[0]:
                            out.append((mkt, parts[0], parts[1].strip() if len(parts) > 1 else parts[0]))
        if out:
            return out
    except FileNotFoundError:
        pass
    except Exception as e:
        print("watchlist.json 讀取失敗，改用 index.html 內建名單：", repr(e)[:100])
    src = open(HTML, encoding="utf-8").read()
    a = src.index("const RAW="); mid = src.index("US:{", a); end = src.index("const $=", a)
    for mkt, seg in (("TW", src[a:mid]), ("US", src[mid:end])):
        for val in re.findall(r'":"([^"]+)"', seg):
            for item in val.split(","):
                parts = item.strip().split(" ", 1)
                if parts[0]:
                    out.append((mkt, parts[0], parts[1] if len(parts) > 1 else parts[0]))
    return out

def _missing():
    """universe.json 記錄的『精選名單裡、今天的公開名單查不到』的台股代號（疑似下市／代號錯誤）"""
    try:
        d = json.load(open(f"{OUT}/universe.json", encoding="utf-8"))["data"]
        return {("TW", c) for c in d.get("MISSING", [])}
    except Exception:
        return set()

def symbols(raw=False):
    """精選名單（去重）。預設會排除 universe.json 標記為查不到的代號，避免每輪白白去抓；raw=True 不排除。"""
    seen, res = set(), []
    for m, c, n in _wl_items():
        if (m, c) not in seen:
            seen.add((m, c)); res.append((m, c, n))
    if not raw:
        miss = _missing()
        res = [e for e in res if (e[0], e[1]) not in miss]
    return res

def sync_watchlist():
    """把 repo 裡的 watchlist.json 複製到輸出資料夾（之後會一起發佈到 data 分支，網站從那裡讀）"""
    try:
        if os.path.exists(WATCHLIST):
            json.load(open(WATCHLIST, encoding="utf-8"))   # 先確認 JSON 格式正確，壞掉的不要發佈
            os.makedirs(OUT, exist_ok=True)
            shutil.copyfile(WATCHLIST, f"{OUT}/watchlist.json"); WRITTEN.append("watchlist.json")
            print("已同步 watchlist.json")
    except Exception as e:
        print("watchlist.json 格式錯誤，未同步：", repr(e)[:120])

def _download(tickers, period):
    df = yf.download(tickers, period=period, interval="1d", group_by="ticker",
                     auto_adjust=False, threads=True, progress=False, timeout=30)
    res = {}
    for t in tickers:
        try:
            d = df[t].dropna(subset=["Open", "High", "Low", "Close"])
        except KeyError:
            continue
        if len(d):
            res[t] = d
    return res

def download(tickers, period):  # 一次最多 100 檔，避免一次要太多被 Yahoo 擋
    res = {}
    for i in range(0, len(tickers), 100):
        res.update(_download(tickers[i:i + 100], period))
    return res

def tw_kinds():
    """代號 → 市場別（L 上市 / O 上櫃 / R 興櫃 / ETF 也算 L），讀自 universe.json；讀不到就回空 dict"""
    try:
        u = json.load(open(f"{OUT}/universe.json", encoding="utf-8"))["data"]
        return {x[0]: x[2] for x in u.get("TW", [])}
    except Exception:
        return {}

def fetch(period, extra=(), only=None, pick=None):
    """only：只抓某個市場（TW/US）；pick：直接指定要抓的 (市場, 代號, 名稱) 清單"""
    kinds = tw_kinds()
    base = pick if pick is not None else symbols() + list(extra)
    syms = list({(m, c): (m, c, n) for m, c, n in base if not only or m == only}.values())
    ysym = {(m, c): (c if m != "TW" else c + (".TWO" if kinds.get(c) == "O" else ".TW")) for m, c, _ in syms}
    got = download(list(ysym.values()), period)
    # 只有 universe 裡查不到分類的台股才重試 .TWO（原本是所有失敗的都重試，請求量會再多一倍，也更容易被限流）
    miss = [(m, c) for (m, c), y in ysym.items() if m == "TW" and y not in got and c not in kinds]
    if miss:
        alt = {k: k[1] + ".TWO" for k in miss}
        got.update(download(list(alt.values()), period)); ysym.update(alt)
    out = {m + c: {"m": m, "df": got[ysym[(m, c)]], "y": ysym[(m, c)]}
           for m, c, _ in syms if ysym[(m, c)] in got}
    print(f"價量：取得 {len(out)}/{len(syms)} 檔")
    if not out:
        sys.exit("沒有抓到任何資料，不更新檔案")
    return out

r = lambda x: round(float(x), 2)
vol = lambda m, v: round(float(v) / 1000) if m == "TW" else int(v)  # 台股換算成「張」
good = lambda v: bool(v) and (not isinstance(v, dict) or any(v.values()))

NEWS_MAX_AGE_DAYS = 14  # 新聞保留上限：來源長期失敗時不要永遠顯示舊新聞
CURATED_FILES = {"history.json", "details.json", "news.json"}  # 只保留目前精選名單的 key，已移除的股票不留殘檔

def _prune(name, data):
    if not isinstance(data, dict):
        return data
    if name in CURATED_FILES:
        try:
            keep = {m + c for m, c, _ in symbols(raw=True)}
            if keep:
                data = {k: v for k, v in data.items() if k in keep}
        except Exception:
            pass
    if name == "news.json":
        cutoff = time.time() - NEWS_MAX_AGE_DAYS * 86400
        data = {k: [n for n in v if not isinstance(n, dict) or n.get("ts", 0) >= cutoff]
                for k, v in data.items() if isinstance(v, list)}
        data = {k: v for k, v in data.items() if v}
    return data

def write(name, data, merge=True):
    os.makedirs(OUT, exist_ok=True)
    path = f"{OUT}/{name}"
    if merge and os.path.exists(path):  # 個別股票這次失敗時，保留上次的資料
        try:
            old = json.load(open(path, encoding="utf-8"))["data"]
            old.update({k: v for k, v in data.items() if good(v)}); data = old
        except Exception:
            pass
    data = _prune(name, data)
    # updated 必須含秒：盤中約 30 秒發佈一次，若只有分鐘精度，前端會把同分鐘內的第二次更新誤判為沒變。
    payload = {"updated": dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"), "data": data}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    WRITTEN.append(name)
    print(f"寫入 {path}（{len(data)} 檔）")

def pmap(fn, items, workers=3):
    with ThreadPoolExecutor(workers) as ex:
        return list(ex.map(fn, items))

def save_history(res):
    data = {}
    for key, v in res.items():
        d = v["df"].tail(130)
        data[key] = [[i.strftime("%Y-%m-%d"), r(x.Open), r(x.High), r(x.Low), r(x.Close), vol(v["m"], x.Volume)]
                     for i, x in d.iterrows()]
    write("history.json", data)

TW_TOP, US_TOP = int(os.environ.get("TW_TOP", 12)), int(os.environ.get("US_TOP", 4))  # 每個分類預抓的檔數

def extra_symbols(u=None):
    """從 universe.json 挑出各分類畫面最常出現的股票（成交金額前幾名），盤中一併抓報價"""
    if u is None:
        try:
            u = json.load(open(f"{OUT}/universe.json", encoding="utf-8"))["data"]
        except Exception:
            return []
        have = {(m, c) for m, c, _ in symbols()}
    else:  # 在 Cloud Run 上呼叫：名單由呼叫端提供，沒有 index.html
        have = set()
    out = []
    for m, n_top in (("TW", TW_TOP), ("US", US_TOP)):  # 台股每個產業前 N、美股每個 GICS 子產業前 N
        groups = {}
        for x in u.get(m, []):
            if m == "TW" and x[2] == "R":  # 興櫃 Yahoo 沒有資料
                continue
            groups.setdefault(x[3], []).append(x)
        for rows in groups.values():
            rows.sort(key=lambda x: x[7] * x[9], reverse=True)  # 成交金額
            out += [(m, x[0], x[1]) for x in rows[:n_top] if (m, x[0]) not in have]
    return out

LIVE_KEEP_DAYS = 2  # live.json 逐檔保留天數：這次沒抓到的股票沿用上次的報價（保留它自己的 ft/t，不會被當成新價格），超過就剔除
YF_BATCH = int(os.environ.get("LIVE_YF_BATCH", 60))  # 台股改走 Yahoo 時，每輪最多抓幾檔（上限；被限流會自動縮小）
_YF = {"cur_h": None, "cur_c": None, "batch": None}   # 輪替游標與目前批次大小（session 是長時間常駐程序，狀態可以留在記憶體）
_MIS = {"bad": 0, "tick": 0, "cookie": None, "extra_cursor": 0}  # bad：連續失敗次數；extra_cursor：extra 名單每輪輪替起點，避免尾段被節流餓死

# ── 台股即時報價：證交所 MIS（mis.twse.com.tw），一個請求可查幾十檔，上市／上櫃都有，比 Yahoo 逐檔請求穩定得多 ──
MIS_URL = "https://mis.twse.com.tw/stock/api/getStockInfo.jsp"
MIS_HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
           "Referer": "https://mis.twse.com.tw/stock/index.jsp", "Accept": "application/json, text/plain, */*"}

def _fnum(x):
    try:
        v = float(str(x).replace(",", ""))
        return v if v > 0 else None
    except Exception:
        return None

def _mis_get(op, url):
    """查詢一批：只打一次、逾時 6 秒。MIS 對單一 IP 節流很嚴，失敗多半是被節流，
    重試只會拖慢整輪並加重節流；呼叫端失敗即停，下一輪再來。"""
    return json.loads(op.open(url, timeout=6).read().decode("utf-8"))

def _mis_opener():
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    op.addheaders = list(MIS_HDR.items())
    return op

def _mis_batches(codes, kinds, chunk):
    """把代號包成不超過 chunk 個 channel 的批次；查不到分類的代號有 tse/otc 兩個 channel，不拆到不同批。"""
    batches, part, size = [], [], 0
    for c in codes:
        k = kinds.get(c)
        chans = [f"otc_{c}.tw"] if k == "O" else [f"tse_{c}.tw"] if k else [f"tse_{c}.tw", f"otc_{c}.tw"]
        if part and size + len(chans) > chunk:
            batches.append(part); part, size = [], 0
        part += chans; size += len(chans)
    if part:
        batches.append(part)
    return batches

def _mis_fetch_batch(part):
    """循序抓一批 MIS（不平行、不重試）：實測 3 路平行會被節流到幾乎全 timeout。"""
    q = urllib.parse.quote("|".join(part), safe="|_.")
    url = f"{MIS_URL}?ex_ch={q}&json=1&delay=0&_={int(time.time() * 1000)}"
    j = _mis_get(_mis_opener(), url)
    arr = j.get("msgArray") or []
    if not arr:   # 空回應＝被節流的訊號：不重試，呼叫端立即停止本輪
        return {"arr": [], "empty": 1, "message": str(j.get("rtmessage") or j.get("rtcode") or "")[:60]}
    return {"arr": arr, "empty": 0, "message": ""}

def mis_quotes(codes, ft, chunk=60, priority=()):
    """回傳 {代號: live.json 格式的報價}。沒有成交價（尚未成交、暫停交易）的股票不會出現在結果裡。

    循序單路抓取：priority（精選名單）先抓、extra 以游標輪替接著抓，批間停頓約 0.7 秒。
    任一批 timeout／空回應／失敗就立即停止本輪後續批次（MIS 節流時硬打只會更糟），
    保留已取得的報價；精選與 extra 的起點每輪輪替，被節流截斷時下一輪換一段優先，不固定餓死尾段。
    """
    kinds = tw_kinds()
    chunk = max(1, int(chunk))
    try:
        gap = max(0.0, min(float(os.environ.get("MIS_GAP_SEC", 0.7)), 3.0))
    except (TypeError, ValueError):
        gap = 0.7
    codes = list(dict.fromkeys(str(c) for c in codes))
    code_set = set(codes)
    prio = [c for c in dict.fromkeys(str(c) for c in priority) if c in code_set]
    prio_set = set(prio)
    extra = [c for c in codes if c not in prio_set]
    # 精選 90 檔＝2 批，若每輪固定順序且第二批常被節流，尾段精選永遠更新不到 → 起點輪替。
    if len(prio) > chunk:
        cur = _MIS.get("prio_cursor", 0) % len(prio)
        prio = prio[cur:] + prio[:cur]
        _MIS["prio_cursor"] = (cur + chunk) % len(prio)
    if len(extra) > chunk:
        cur = _MIS.get("extra_cursor", 0) % len(extra)
        extra = extra[cur:] + extra[:cur]
        _MIS["extra_cursor"] = (cur + chunk) % len(extra)
    batches = _mis_batches(prio, kinds, chunk) + _mis_batches(extra, kinds, chunk)
    chan_count = sum(len(part) for part in batches)

    # 查詢 API 實測不需要 cookie；取 cookie 的頁面若 404 就記住，之後只每 30 輪試一次（避免每輪白打一個請求）
    if _MIS["cookie"] is not False or _MIS["tick"] % 30 == 0:
        try:
            _mis_opener().open("https://mis.twse.com.tw/stock/index.jsp", timeout=6).read(); _MIS["cookie"] = True
        except Exception as e:
            if _MIS["cookie"] is not False:
                print("MIS 取 cookie 失敗（查詢 API 不需要 cookie，之後略過這一步）：", repr(e)[:80])
            _MIS["cookie"] = False

    out, errs, empty, noz, got_msg, done = {}, 0, 0, 0, 0, 0
    for i, part in enumerate(batches):
        if i:
            time.sleep(gap)
        try:
            res = _mis_fetch_batch(part)
        except Exception as e:
            errs += 1
            print(f"MIS 第 {i + 1}/{len(batches)} 批失敗（{repr(e)[:100]}），停止本輪後續批次")
            break
        if res.get("empty"):
            empty += 1
            print(f"MIS 第 {i + 1}/{len(batches)} 批回傳空資料（疑似節流：{res.get('message', '')}），停止本輪後續批次")
            break
        done += 1
        arr = res.get("arr") or []
        got_msg += len(arr)
        for m in arr:
            c, p, d = m.get("c"), _fnum(m.get("z")), str(m.get("d") or "")
            if not c or len(d) != 8:
                continue
            if p is None:
                noz += 1; continue
            o = _fnum(m.get("o")) or p
            h = _fnum(m.get("h")) or max(o, p)
            l = _fnum(m.get("l")) or min(o, p)
            pc = _fnum(m.get("y"))
            out[str(c)] = {"t": f"{d[:4]}-{d[4:6]}-{d[6:8]}", "o": r(o), "h": r(h), "l": r(l), "p": r(p),
                           "v": int(_fnum(m.get("v")) or 0),   # MIS 的累計成交量單位已經是「張」
                           "pc": r(pc) if pc else None, "ft": ft}
    print(f"MIS：查 {chan_count} 個代碼（精選優先 {len(prio)} 檔、extra 輪替 {len(extra)} 檔、循序 {len(batches)} 批），"
          f"完成 {done} 批，回應 {got_msg} 筆，取得成交價 {len(out)} 檔（尚無成交價 {noz} 檔、空回應 {empty} 批、失敗 {errs} 批）")
    if (errs or empty) and not out:
        raise RuntimeError("MIS 全部失敗")
    return out

# ── 台股即時報價第二路：Fugle 富果行情 API（選用，免費基本方案日內行情 60 次/分鐘、一檔一次）──
# 只有環境變數 FUGLE_API_KEY 有值時才啟用（金鑰放 GitHub Secrets、由 workflow 以 env 傳入，絕不寫進程式或 log）。
# 用途是補 MIS 沒抓到的缺口（精選缺口優先、其他名單輪替），不與 MIS 重複抓同一檔，兩路產能相加。
FUGLE_URL = "https://api.fugle.tw/marketdata/v1.0/stock/intraday/quote/"
_FUGLE = {"calls": [], "prio_cursor": 0, "extra_cursor": 0, "disabled_until": 0.0}

def _fugle_env_int(name, default, lo, hi):
    try:
        return max(lo, min(int(os.environ.get(name, default)), hi))
    except (TypeError, ValueError):
        return default

def _fugle_quote(code, ft, key):
    """查一檔 Fugle 即時報價 → live.json 格式；尚無成交價（closePrice 缺）回 None。"""
    req = urllib.request.Request(FUGLE_URL + urllib.parse.quote(code, safe=""),
                                 headers={"X-API-KEY": key, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as resp:
        j = json.loads(resp.read().decode("utf-8"))
    p, d = _fnum(j.get("closePrice")), str(j.get("date") or "")
    if p is None or str(j.get("symbol") or code) != code:
        return None
    try:
        dt.date.fromisoformat(d)
    except ValueError:
        return None
    o = _fnum(j.get("openPrice")) or p
    h = max(_fnum(j.get("highPrice")) or p, o, p)
    l = min(_fnum(j.get("lowPrice")) or p, o, p)
    pc = _fnum(j.get("previousClose"))
    vol = (j.get("total") or {}).get("tradeVolume")
    return {"t": d, "o": r(o), "h": r(h), "l": r(l), "p": r(p),
            "v": int(_fnum(vol) or 0),   # Fugle 累計成交量單位為「張」，與 MIS 一致
            "pc": r(pc) if pc else None, "ft": ft}

def fugle_quotes(codes, ft, priority=()):
    """補抓 MIS 缺口：priority（精選缺口）優先、其餘輪替，每輪上限與每分鐘額度都自我節流。

    免費方案 60 次/分鐘：預設每輪最多 40 檔（額度分配更均勻，少出現整輪跳過）、
    滾動 60 秒視窗最多 55 次留安全邊際（可用 FUGLE_PER_ROUND／FUGLE_PER_MIN 調整，付費方案可調高）。
    401/403（金鑰或方案問題）停用至 session 結束；429 停 65 秒；其他錯誤只跳過該檔。
    沒有 FUGLE_API_KEY 時直接回 {}，行為與未接 Fugle 時完全相同。
    """
    key = os.environ.get("FUGLE_API_KEY", "").strip()
    if not key:
        return {}
    now = time.time()
    if now < _FUGLE["disabled_until"]:
        return {}
    # 分片時額度是帳號共用的：未明確設定 FUGLE_PER_MIN/ROUND 時，依 SHARD_COUNT 自動均分總額度，
    # 三片同時用 Fugle 也不會超過免費方案 60 次/分鐘（明確設定環境變數則以設定為準，付費方案可調高）。
    shards = _fugle_env_int("SHARD_COUNT", 1, 1, 8)
    per_min = _fugle_env_int("FUGLE_PER_MIN", max(1, 55 // shards), 1, 2000)
    per_round = _fugle_env_int("FUGLE_PER_ROUND", max(1, 40 // shards), 1, 2000)
    _FUGLE["calls"] = [t for t in _FUGLE["calls"] if now - t < 60]
    budget = min(per_round, per_min - len(_FUGLE["calls"]))
    if budget <= 0:
        print("Fugle：本分鐘額度已用完，這一輪跳過")
        return {}
    codes = [c for c in dict.fromkeys(str(c) for c in codes) if re.fullmatch(r"[0-9A-Za-z]{4,6}", c)]
    code_set = set(codes)
    prio = [c for c in dict.fromkeys(str(c) for c in priority) if c in code_set]
    prio_set = set(prio)
    extra = [c for c in codes if c not in prio_set]
    def rotate(lst, cursor_key, k):
        if not lst or k <= 0:
            return []
        cur = _FUGLE[cursor_key] % len(lst)
        _FUGLE[cursor_key] = (cur + k) % len(lst)
        return [lst[(cur + i) % len(lst)] for i in range(min(k, len(lst)))]
    pick_prio = rotate(prio, "prio_cursor", budget)
    pick = pick_prio + rotate(extra, "extra_cursor", budget - len(pick_prio))
    if not pick:
        return {}
    _FUGLE["calls"] += [now] * len(pick)   # 先預留額度，平行請求也不會超打
    out, fails = {}, 0
    def one(code):
        try:
            return code, _fugle_quote(code, ft, key), None
        except Exception as e:
            return code, None, e
    with ThreadPoolExecutor(max_workers=5) as ex:
        for code, rec, err in ex.map(one, pick):
            if rec:
                out[code] = rec
            elif err is not None:
                fails += 1
                status = getattr(err, "code", None)
                if status in (401, 403):
                    _FUGLE["disabled_until"] = float("inf")
                    print(f"Fugle 回 {status}（金鑰或方案權限問題），本 session 停用 Fugle；請確認 FUGLE_API_KEY 與方案")
                elif status == 429:
                    _FUGLE["disabled_until"] = time.time() + 65
                    print("Fugle 回 429（額度上限），停 65 秒再試")
    print(f"Fugle：補抓 {len(pick)} 檔（精選缺口 {len(pick_prio)}／其他 {len(pick) - len(pick_prio)}），"
          f"取得 {len(out)} 檔、失敗 {fails} 檔，本分鐘已用 {len(_FUGLE['calls'])}/{per_min} 次")
    return out

def _rec(v, ft):
    d = v["df"]; x = d.iloc[-1]
    return {"t": d.index[-1].strftime("%Y-%m-%d"), "o": r(x.Open), "h": r(x.High), "l": r(x.Low),
            "p": r(x.Close), "v": vol(v["m"], x.Volume),
            "pc": r(d.iloc[-2].Close) if len(d) > 1 else None, "ft": ft}

def _bar_date(v):
    try:
        t = str(v["t"])
        if len(t) == 10:  # 新格式 YYYY-MM-DD
            return dt.date.fromisoformat(t)
        ref = dt.datetime.strptime(str(v["ft"])[:10], "%Y-%m-%d").date()  # 舊格式 mm-dd：用 ft 的年份推
        d = dt.date(ref.year, int(t[:2]), int(t[3:5]))
        return d.replace(year=d.year - 1) if d > ref + dt.timedelta(days=1) else d
    except Exception:
        return None

def _take(lst, key, k):
    n = len(lst)
    if not n or k <= 0:
        return []
    k = min(k, n)
    cur = _YF[key]
    if cur is None:   # 依時鐘決定起點：程式重啟後不會永遠從頭開始
        cur = (int(time.time() // 60) * k) % n
    cur %= n
    _YF[key] = (cur + k) % n
    return [lst[(cur + i) % n] for i in range(k)]

def yf_rotate(hot, cold, ft):
    """用 Yahoo 抓『下一批』：hot（精選名單）與 cold（其他名單）各有一個游標，每輪往後移，輪流湊齊整份名單。
    精選名單最多佔每輪一半（其他名單不夠時把名額讓給精選），所以精選名單的更新頻率比其他名單高。
    批次大小依成功率自動調整：成功率太低（多半是被限流）就減半，成功率高就慢慢加回去。"""
    if not hot and not cold:
        return {}
    st = _YF
    if st["batch"] is None:
        st["batch"] = YF_BATCH
    b = max(1, min(st["batch"], len(hot) + len(cold)))
    kh = min(len(hot), max(b // 2, b - len(cold)))
    pick = _take(hot, "cur_h", kh) + _take(cold, "cur_c", b - kh)
    got = {}
    try:
        for key, v in fetch("5d", pick=pick).items():
            got[key] = _rec(v, ft)
    except (Exception, SystemExit) as e:
        print("Yahoo 這一批失敗：", repr(e)[:120])
    ratio = len(got) / len(pick)
    if ratio < 0.5: st["batch"] = max(10, st["batch"] // 2)
    elif ratio > 0.9: st["batch"] = min(YF_BATCH, st["batch"] + 10)
    print(f"Yahoo 輪替：本輪 {len(pick)} 檔（精選 {kh}／其他 {len(pick) - kh}）取得 {len(got)} 檔，下輪批次 {st['batch']}，"
          f"進度 精選 {st['cur_h'] or 0}/{len(hot)}、其他 {st['cur_c'] or 0}/{len(cold)}")
    return got

_IN_SESSION = False  # 只有 session 模式才分片；workflow 的 matrix 對所有模式都展開 3 個 job，非 session 不能跟著分片

def _shard_env():
    """原始分片環境變數 → (index, count)。解析失敗或未設定時回 (0, 1)＝不分片。"""
    try:
        count = max(1, min(int(os.environ.get("SHARD_COUNT", 1)), 8))
        index = int(os.environ.get("SHARD_INDEX", 0)) % count
    except (TypeError, ValueError):
        index, count = 0, 1
    return index, count

def _shard():
    """分片設定（多 session 分片抓取用）：session 模式且 SHARD_COUNT>1 時依代號穩定切分、寫 live-{index}.json，
    讓不同 runner IP 各抓一片，避開 MIS 單一 IP 節流。非 session 模式一律不分片（寫 live.json、抓完整名單），
    避免 daily/universe/live 等被 matrix ×3 各抓 1/3 又互相覆蓋。"""
    if not _IN_SESSION:
        return 0, 1, "live.json"
    index, count = _shard_env()
    return index, count, ("live.json" if count == 1 else f"live-{index}.json")

def _non_session_skip(mode):
    """非 session 模式是否應直接結束：matrix 展開的非 shard 0 job 不抓取、不發佈，只由 shard 0 完整執行一次。"""
    if mode == "session":
        return False
    index, count = _shard_env()
    return count > 1 and index != 0

def _relay_allowed():
    """接力 dispatch 只准 shard 0：一次 gh workflow run 會啟動完整 matrix（3 個分片 job），
    若 3 個分片都觸發接力會變成 3×3＝9 個 job。未分片時 index 為 0，行為不變。"""
    return _shard_env()[0] == 0

def _in_shard(mk, code, index, count):
    if count == 1:
        return True
    import zlib
    return zlib.crc32(f"{mk}{code}".encode()) % count == index

def live(mk=None, keep_min=0):
    """台股：證交所 MIS 為主、Fugle 補缺口（有金鑰才啟用）、Yahoo 為備援；美股：Yahoo。（keep_min 保留參數相容，已不使用）"""
    mk = mk or ("TW" if dt.datetime.now(dt.timezone.utc).hour < 8 else "US")  # 台股時段抓台股、美股時段抓美股
    extra = [e for e in extra_symbols() if e[0] == mk]
    print(f"精選名單 + 額外 {len(extra)} 檔（{mk}）")
    now = dt.datetime.now(TZ)
    ft = now.strftime("%Y-%m-%d %H:%M:%S")
    shard_i, shard_n, live_file = _shard()
    curated = [e for e in symbols() if e[0] == mk and _in_shard(mk, e[1], shard_i, shard_n)]
    extra = [e for e in extra if _in_shard(mk, e[1], shard_i, shard_n)]
    if shard_n > 1:
        print(f"分片 {shard_i}/{shard_n}：精選 {len(curated)} 檔、額外 {len(extra)} 檔 → {live_file}")
    wanted = list({(m, c): (m, c, n) for m, c, n in curated + extra}.values())
    data, src = {}, "yf"
    if mk == "TW":
        _MIS["tick"] += 1
        if _MIS["bad"] >= 3 and _MIS["tick"] % 10:   # MIS 連續失敗 >=3：每 10 輪才探測一次（成功即恢復），避免每輪浪費 6 秒 timeout
            print("MIS 近期連續失敗，這一輪略過")
        else:
            try:
                data.update({"TW" + c: v for c, v in mis_quotes(
                    [c for _, c, _ in wanted], ft, priority=[c for _, c, _ in curated]).items()})
                _MIS["bad"] = 0
                if data: src = "mis"
            except Exception as e:
                _MIS["bad"] += 1
                print("MIS 失敗：", repr(e))
        raw = curated
        if src == "mis":
            lost = [c for _, c, _ in wanted if "TW" + c not in data]
            lost_raw = [c for _, c, _ in raw if "TW" + c not in data]
            if lost:
                print(f"MIS 未取得 {len(lost)} 檔（其中精選 {len(lost_raw)} 檔）：精選 {lost_raw[:10]}｜其他 {[c for c in lost if c not in lost_raw][:10]}")
        # 第二路 Fugle（有 FUGLE_API_KEY 才啟用）：只補 MIS 缺口，精選缺口優先，不重複抓
        try:
            missing = [c for _, c, _ in wanted if "TW" + c not in data]
            got_fugle = fugle_quotes(missing, ft, priority=[c for _, c, _ in raw if "TW" + c not in data])
            data.update({"TW" + c: v for c, v in got_fugle.items()})
            if got_fugle and src != "mis":
                src = "fugle"
        except Exception as e:
            print("Fugle 失敗：", repr(e)[:120])
        got_raw = sum(1 for _, c, _ in raw if "TW" + c in data)
        if got_raw < len(raw) * 0.5:   # MIS+Fugle 沒資料（或太少）：改用 Yahoo，每輪抓不同的一批，輪流湊齊全部名單
            rawset = {c for _, c, _ in raw}
            rest = [e for e in wanted if "TW" + e[1] not in data]
            data.update(yf_rotate([e for e in rest if e[1] in rawset], [e for e in rest if e[1] not in rawset], ft))
    else:
        try:
            # 用 pick 指定已分片的精選＋extra 名單；若用 fetch(extra, only=mk)，fetch 會自己再抓
            # 完整精選名單（symbols()），3 個分片就會各抓全部美股精選，分片形同虛設。
            for key, v in fetch("5d", pick=wanted).items():
                data[key] = _rec(v, ft)
        except (Exception, SystemExit) as e:
            print("Yahoo 失敗：", repr(e)[:120])
    fresh = len(data)
    codes = sorted(k[len(mk):] if k.startswith(mk) else k for k in data)   # 本輪實際抓到最新報價的代號（TW/US 前綴去掉）
    lim = int(os.environ.get("LOG_CODES_MAX", 0))   # 0＝全部列出；填數字＝最多列幾檔；-1＝不列
    if lim >= 0 and codes:
        shown = codes if lim == 0 else codes[:lim]
        print(f"本輪最新報價 {len(codes)} 檔：{' '.join(shown)}" + (f" …（另 {len(codes) - lim} 檔略）" if lim and len(codes) > lim else ""), flush=True)
    # 這次沒抓到的股票沿用上次報價（ft/t 保持原樣）。同市場的舊報價若 K 棒日期比這次新抓到的還舊就丟掉，
    # 避免前端把舊日期的 K 棒接在最新一根後面；另一個市場的名單照舊保留到超過保留天數。
    try:
        old = json.load(open(f"{OUT}/{live_file}", encoding="utf-8"))["data"]
    except Exception:
        old = {}
    cutoff = (now - dt.timedelta(days=LIVE_KEEP_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    dates = [d for d in (_bar_date(v) for k, v in data.items() if k.startswith(mk)) if d]
    newest = max(dates) if dates else None
    kept = 0
    for key, v in old.items():
        if key in data or str(v.get("ft", "")) < cutoff:
            continue
        if key.startswith(mk) and newest:
            bd = _bar_date(v)
            if bd is None or bd < newest:
                continue
        data[key] = v; kept += 1
    print(f"{live_file}：本次 {fresh} 檔 + 保留舊資料 {kept} 檔")
    write(live_file, data, merge=False)
    today = dt.datetime.now(ZoneInfo(MKT[mk][0])).strftime("%Y-%m-%d")   # 該市場當地日期，用來判斷今天有沒有開盤
    mine = [v for k, v in data.items() if k.startswith(mk) and v.get("ft") == ft]
    return {"n": len(mine), "today": sum(1 for v in mine if v.get("t") == today), "src": src, "file": live_file}

def details(res):
    def one(kv):
        key, v = kv
        out = {"div": [], "ttm": 0, "info": {}}
        t = yf.Ticker(v["y"])
        try:
            dv = t.dividends
            if len(dv):
                out["div"] = [[i.strftime("%Y-%m-%d"), float(x)] for i, x in dv.items()][::-1][:8]
                now = pd.Timestamp.now(tz=dv.index.tz) if dv.index.tz else pd.Timestamp.now()
                out["ttm"] = round(float(dv[dv.index >= now - pd.Timedelta(days=365)].sum()), 4)
        except Exception as e:
            print("股利失敗", key, e)
        try:
            i = t.info or {}
            keys = {"sector": "sector", "industry": "industry", "cap": "marketCap", "pe": "trailingPE",
                    "eps": "trailingEps", "hi": "fiftyTwoWeekHigh", "lo": "fiftyTwoWeekLow",
                    "emp": "fullTimeEmployees", "web": "website"}
            out["info"] = {k: i[y] for k, y in keys.items() if i.get(y) is not None}
            if i.get("longBusinessSummary"):
                out["info"]["sum"] = i["longBusinessSummary"][:240] + "…"
        except Exception as e:
            print("公司資訊失敗", key, e)
        time.sleep(0.3)
        return key, out
    write("details.json", dict(pmap(one, res.items())))

def gnews(m, code, name):
    q = f"{name} 股票" if m == "TW" else f"{name} {code} stock"
    loc = "hl=zh-TW&gl=TW&ceid=TW:zh-Hant" if m == "TW" else "hl=en-US&gl=US&ceid=US:en"
    for when in ("2d", "7d"):
        url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q + ' when:' + when)}&{loc}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            root = ET.fromstring(urllib.request.urlopen(req, timeout=20).read())
        except Exception as e:
            print("新聞失敗", code, e); continue
        items = []
        for it in root.iter("item"):
            title, src = it.findtext("title") or "", it.findtext("source") or ""
            if src and title.endswith(" - " + src):
                title = title[: -len(src) - 3]
            try:
                d = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
            except Exception:
                continue
            items.append({"t": title, "s": src, "u": it.findtext("link") or "", "ts": int(d.timestamp()),
                          "d": d.astimezone(TZ).strftime("%m-%d %H:%M")})
        items.sort(key=lambda x: -x["ts"])
        if items:
            return items[:6]
    return []

def news():
    def one(x):
        time.sleep(0.3)
        return x[0] + x[1], gnews(*x)
    write("news.json", dict(pmap(one, symbols())))

IND = {"01":"水泥工業","02":"食品工業","03":"塑膠工業","04":"紡織纖維","05":"電機機械","06":"電器電纜","08":"玻璃陶瓷","09":"造紙工業","10":"鋼鐵工業","11":"橡膠工業","12":"汽車工業","14":"建材營造","15":"航運業","16":"觀光餐旅","17":"金融保險","18":"貿易百貨","19":"綜合","20":"其他","21":"化學工業","22":"生技醫療","23":"油電燃氣","24":"半導體業","25":"電腦及週邊","26":"光電業","27":"通信網路","28":"電子零組件","29":"電子通路","30":"資訊服務","31":"其他電子","32":"文化創意","33":"農業科技","34":"電子商務","35":"綠能環保","36":"數位雲端","37":"運動休閒","38":"居家生活"}
ETFS = {"SPY":"SPDR S&P 500","QQQ":"Invesco QQQ","VOO":"Vanguard S&P 500","VTI":"Vanguard Total Market","IWM":"iShares Russell 2000","DIA":"SPDR Dow Jones","SMH":"VanEck Semiconductor","SOXX":"iShares Semiconductor","XLK":"Tech Select SPDR","XLF":"Financial Select SPDR","XLE":"Energy Select SPDR","XLV":"Health Care Select SPDR","ARKK":"ARK Innovation","TLT":"iShares 20+Y Treasury","GLD":"SPDR Gold","SCHD":"Schwab US Dividend","VIG":"Vanguard Div Appreciation","IBIT":"iShares Bitcoin Trust"}
UA = {"User-Agent": "Mozilla/5.0"}
def jget(url, tries=3):
    """JSON GET，失敗退避重試（證交所 OpenAPI 偶發 5xx 不要整批沿用舊資料）。"""
    last = None
    for i in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        except Exception as e:
            last = e
            if i < tries - 1:
                time.sleep(2 * (i + 1))
    raise last

def pick(d, *ks):
    for k in ks:
        if d.get(k) not in (None, ""):
            return d[k]

def num(x):
    try:
        return float(str(x).replace(",", "").replace("+", ""))
    except Exception:
        return None

def tw_universe():
    info = {}
    for mk, url in (("L", "https://openapi.twse.com.tw/v1/opendata/t187ap03_L"),
                    ("O", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_O"),
                    ("R", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap03_R")):
        try:
            data = jget(url)
            for d in data:
                c = pick(d, "公司代號", "SecuritiesCompanyCode")
                if c:
                    v = str(pick(d, "產業別", "SecuritiesIndustryCode", "IndustryCode") or "")
                    info[str(c)] = IND.get(v.zfill(2), v or "其他")
            print(f"基本資料 {mk}：{len(data)} 筆；欄位", list(data[0])[:6] if data else "")
        except Exception as e:
            print("基本資料失敗", mk, e)
    q = {}
    keep = re.compile(r"\d{4}|00\d{2,4}[A-Z]?")   # 一般股票（含 DR）與 ETF；權證（5~6 碼）、受益憑證、ETN、特別股等都不要
    def add(c, name, o, h, l, cl, ch, v, mk, date=None):
        if c and cl and keep.fullmatch(str(c)):
            q[str(c)] = [str(c), name, mk, o or cl, h or cl, l or cl, cl, ch or 0, round((v or 0) / 1000), date or ""]
    def mmdd(x):  # 民國／西元日期字串 → "YYYY-MM-DD"；認不出來就回空字串（函式名保留相容）
        return (roc_date(x) or "") if x else ""
    twse_day = ""
    try:  # STOCK_DAY_ALL 沒有日期欄位：用「每日市場成交資訊」最新一天當作上市行情的日期（後面還會用舊檔比對，確認資料真的更新了）
        ds = [roc_date(d.get("Date")) for d in jget("https://openapi.twse.com.tw/v1/exchangeReport/FMTQIK") if d.get("Date")]
        ds = [x for x in ds if x]
        twse_day = max(ds) if ds else ""
    except Exception as e:
        print("上市資料日期取得失敗", e)
    try:
        for d in jget("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"):
            add(d.get("Code"), d.get("Name"), num(d.get("OpeningPrice")), num(d.get("HighestPrice")), num(d.get("LowestPrice")),
                num(d.get("ClosingPrice")), num(d.get("Change")), num(d.get("TradeVolume")), "L",
                mmdd(pick(d, "Date", "date", "日期")) or twse_day)
    except Exception as e:
        print("上市行情失敗", e)
    try:
        for d in jget("https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"):
            add(d.get("SecuritiesCompanyCode"), d.get("CompanyName"), num(d.get("Open")), num(d.get("High")), num(d.get("Low")),
                num(d.get("Close")), num(d.get("Change")), num(d.get("TradingShares")), "O", mmdd(pick(d, "Date", "date", "日期")))
    except Exception as e:
        print("上櫃行情失敗", e)
    try:  # 興櫃：欄位名稱未經驗證，失敗會略過
        for d in jget("https://www.tpex.org.tw/openapi/v1/tpex_esb_latest_statistics"):
            cl, pv = num(pick(d, "LatestPrice", "Close")), num(pick(d, "PreviousAveragePrice"))
            add(d.get("SecuritiesCompanyCode"), d.get("CompanyName"), None, None, None, cl, (cl - pv) if cl and pv else 0,
                num(pick(d, "TradingVolume", "TransactionVolume", "Volume")), "R")
    except Exception as e:
        print("興櫃行情失敗", e)
    print(f"台股行情：{len(q)} 檔")
    return [[c, x[1], x[2], "ETF" if c.startswith("00") else info.get(c, "興櫃" if x[2] == "R" else "其他")] + x[3:]
            for c, x in q.items()]

def us_universe():
    names = {}
    for url in ("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", "https://en.wikipedia.org/wiki/Nasdaq-100"):
        try:
            html = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8")
            for t in pd.read_html(io.StringIO(html)):
                cols = [str(c) for c in t.columns]
                sym = next((c for c in ("Symbol", "Ticker") if c in cols), None)
                if sym and "GICS Sector" in cols:
                    nm = next((c for c in ("Security", "Company") if c in cols), sym)
                    sub = "GICS Sub-Industry" if "GICS Sub-Industry" in cols else "GICS Sector"
                    for _, row in t.iterrows():
                        names.setdefault(str(row[sym]).strip().replace(".", "-"), (str(row[nm]), str(row["GICS Sector"]), str(row[sub])))
        except Exception as e:
            print("美股名單失敗", url, e)
    for sy, n in ETFS.items():
        names[sy] = (n, "ETF", "ETF")
    tk, rows = list(names), []
    for i in range(0, len(tk), 100):
        for t, d in download(tk[i:i + 100], "5d").items():
            if len(d) < 2:
                continue
            x, p = d.iloc[-1], d.iloc[-2]
            n, sec, sub = names[t]
            rows.append([t, n, sec, sub, r(x.Open), r(x.High), r(x.Low), r(x.Close), r(x.Close - p.Close), int(x.Volume), d.index[-1].strftime("%Y-%m-%d")])
    print(f"美股：{len(rows)}/{len(tk)} 檔")
    return rows

def _guard_dates(new_rows, old_rows):
    """官方資料有時 15:30 還沒更新（內容還是前一天）。如果新舊兩份 90% 以上的股票 開高低收量 完全一樣，
    就視為『資料沒更新』，沿用舊檔的資料日期，避免把前一天的價格標成今天。"""
    oldm = {x[0]: x for x in old_rows if len(x) > 10 and x[10]}
    pairs = [(x, oldm[x[0]]) for x in new_rows if x[0] in oldm]
    if len(pairs) < 50:
        return 0
    same = sum(1 for x, o in pairs if x[4:8] == o[4:8] and x[9] == o[9])
    if same / len(pairs) > 0.9:
        for x, o in pairs:
            x[10] = o[10]
        print(f"台股行情內容與上次相同（{same}/{len(pairs)}），資料日期維持 {pairs[0][1][10]}")
    return same

def _watch_missing(tw_rows):
    """精選名單的台股代號，如果不在今天的完整名單裡 → 疑似下市或代號錯誤。名單太少（可能抓失敗）時不判斷。"""
    if len(tw_rows) < 1000:
        return []
    have = {x[0] for x in tw_rows}
    miss = sorted(c for m, c, _ in symbols(raw=True) if m == "TW" and c not in have)
    if miss:
        print("精選名單中查不到的台股（疑似下市／代號錯誤，網站不顯示、也不再抓價）：", miss)
    return miss

def universe(only=None):
    """only="TW" 時只重抓台股名單，美股沿用上次的結果"""
    data = {}
    for k, fn in (("TW", tw_universe), ("US", us_universe)):
        if only and k != only:
            data[k] = []; continue
        try:
            data[k] = fn()
        except Exception as e:
            print(k, "名單失敗", e); data[k] = []
    try:  # 某市場這次抓不到時，保留上次的資料
        old = json.load(open(f"{OUT}/universe.json", encoding="utf-8"))["data"]
        for k in data:
            if not data[k]:
                data[k] = old.get(k, [])
            else:
                _guard_dates(data[k], old.get(k, []))
    except Exception:
        pass
    if not any(data.values()):
        sys.exit("全市場名單全部失敗，不更新檔案")
    data["MISSING"] = _watch_missing(data.get("TW", []))
    write("universe.json", data, merge=False)

def daily():
    try:
        res = fetch("8mo")
    except (Exception, SystemExit) as e:  # Yahoo 掛掉/限流時，法人、行事曆、名單等不依賴價量的更新照跑
        print("daily 價量抓取失敗，略過 K 線與公司資訊，其餘照常更新：", repr(e)[:160])
        res = {}
    if res:
        save_history(res)
    for step in (details, news, universe, chips, calendar):  # 其中一項失敗不影響其他
        if step is details and not res:
            continue
        try:
            step(res) if step is details else step()
        except Exception as e:
            print(step.__name__, "失敗：", e)



# ───────────── 金融行情：匯率 / 加密貨幣 / 全球指數・商品・利率（markets.json） ─────────────
MK = {  # 分組 → [(Yahoo 代號, 顯示名稱, 子分類)]
    "FX": [],  # 在下面 MK["FX"] 設定
    "CR": [(f"{c}-USD", n, "加密貨幣") for c, n in (("BTC", "Bitcoin"), ("ETH", "Ethereum"), ("BNB", "BNB"), ("SOL", "Solana"),
           ("XRP", "XRP"), ("DOGE", "Dogecoin"), ("ADA", "Cardano"), ("TRX", "TRON"), ("AVAX", "Avalanche"),
           ("LINK", "Chainlink"), ("DOT", "Polkadot"), ("LTC", "Litecoin"))],
    "GL": [("^TWII", "台灣加權指數", "股市指數"), ("^TWOII", "櫃買指數", "股市指數"), ("^GSPC", "S&P 500", "股市指數"),
           ("^IXIC", "那斯達克", "股市指數"), ("^DJI", "道瓊工業", "股市指數"), ("^SOX", "費城半導體", "股市指數"),
           ("^N225", "日經 225", "股市指數"), ("^HSI", "恆生指數", "股市指數"), ("^KS11", "韓國 KOSPI", "股市指數"),
           ("^GDAXI", "德國 DAX", "股市指數"), ("^FTSE", "英國富時 100", "股市指數"), ("^VIX", "VIX 恐慌指數", "股市指數"),
           ("GC=F", "黃金", "商品"), ("SI=F", "白銀", "商品"), ("CL=F", "WTI 原油", "商品"), ("BZ=F", "布蘭特原油", "商品"),
           ("HG=F", "銅", "商品"), ("NG=F", "天然氣", "商品"),
           ("^IRX", "美國 3 個月公債", "利率"), ("^FVX", "美國 5 年公債", "利率"), ("^TNX", "美國 10 年公債", "利率"), ("^TYX", "美國 30 年公債", "利率")],
}
rr = lambda x: round(float(x), 6 if abs(x) < 1 else 4 if abs(x) < 100 else 2)

def cg_top():  # CoinGecko 免金鑰公開 API：市值排名、1h/24h/7d、全球市值與 BTC 占比
    d = jget("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=100&page=1&price_change_percentage=1h,24h,7d")
    g = jget("https://api.coingecko.com/api/v3/global")["data"]
    return {"coins": {x["symbol"].upper(): [x.get("market_cap_rank"), x.get("market_cap"), x.get("total_volume"),
            x.get("price_change_percentage_1h_in_currency"), x.get("price_change_percentage_24h_in_currency"),
            x.get("price_change_percentage_7d_in_currency")] for x in d},
            "mcap": g["total_market_cap"]["usd"], "chg": g["market_cap_change_percentage_24h_usd"], "btcd": g["market_cap_percentage"]["btc"]}

def fng():  # 加密貨幣恐懼與貪婪指數（alternative.me），近 30 天
    return [[int(i["value"]), i["value_classification"]] for i in jget("https://api.alternative.me/fng/?limit=30")["data"]]

BH = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "text/csv,text/html,application/json,*/*", "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8"}

def _get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=BH), timeout=40).read()
        except Exception as e:
            last = e; time.sleep(2 * (i + 1))
    raise last

def alt_rates():
    """多來源參考匯率（皆為中間價，換算成「1 單位外幣 = 多少台幣」）：open.er-api.com、開源 currency-api（jsDelivr）、rter.info"""
    codes = [c for c, _, _ in FXC]; out, errs = {}, []
    try:
        r_ = jget("https://open.er-api.com/v6/latest/USD")["rates"]
        out["er"] = {c: rr(r_["TWD"] / r_[c]) for c in codes if r_.get(c)}
    except Exception as e:
        errs.append(f"open.er-api：{str(e)[:50]}")
    try:
        r_ = jget("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/twd.json")["twd"]
        out["oss"] = {c: rr(1 / r_[c.lower()]) for c in codes if r_.get(c.lower())}
    except Exception as e:
        errs.append(f"currency-api：{str(e)[:50]}")
    try:
        r_ = jget("https://tw.rter.info/capi.php"); t = r_["USDTWD"]["Exch"]
        out["rt"] = {c: rr(t if c == "USD" else t / r_["USD" + c]["Exch"]) for c in codes if c == "USD" or r_.get("USD" + c)}
    except Exception as e:
        errs.append(f"rter.info：{str(e)[:50]}")
    if not out:
        raise RuntimeError("；".join(errs))
    out["errs"] = errs
    return out

FXC = [("USD", "美元", "主要貨幣"), ("EUR", "歐元", "主要貨幣"), ("GBP", "英鎊", "主要貨幣"), ("AUD", "澳幣", "主要貨幣"),
       ("CAD", "加幣", "主要貨幣"), ("NZD", "紐幣", "主要貨幣"), ("CHF", "瑞士法郎", "主要貨幣"),
       ("JPY", "日圓", "亞洲鄰近"), ("CNY", "人民幣", "亞洲鄰近"), ("HKD", "港幣", "亞洲鄰近"), ("KRW", "韓元", "亞洲鄰近"),
       ("MOP", "澳門幣", "亞洲鄰近"), ("SGD", "新加坡幣", "亞洲鄰近"), ("THB", "泰銖", "亞洲鄰近"), ("MYR", "馬來幣", "亞洲鄰近"),
       ("PHP", "菲律賓披索", "亞洲鄰近"), ("IDR", "印尼盾", "亞洲鄰近"), ("VND", "越南盾", "亞洲鄰近"), ("INR", "印度盧比", "亞洲鄰近")]
USDBASE = {"JPY", "KRW", "CNY", "HKD", "MOP", "SGD", "THB", "MYR", "PHP", "IDR", "VND", "INR", "CAD", "CHF"}   # Yahoo 報價方向：USDxxx（其餘是 xxxUSD）
MK["FX"] = [(f"{c}TWD=X", f"{n}/台幣", sub) for c, n, sub in FXC] + [
    ("EURUSD=X", "歐元/美元", "國際"), ("GBPUSD=X", "英鎊/美元", "國際"), ("AUDUSD=X", "澳幣/美元", "國際"), ("USDJPY=X", "美元/日圓", "國際"),
    ("EURJPY=X", "歐元/日圓", "國際"), ("USDCNY=X", "美元/人民幣", "國際"), ("USDKRW=X", "美元/韓元", "國際"), ("USDHKD=X", "美元/港幣", "國際"),
    ("USDSGD=X", "美元/新加坡幣", "國際"), ("USDTHB=X", "美元/泰銖", "國際"), ("DX-Y.NYB", "美元指數 DXY", "國際")]

def fx_derive(got, cur):
    """X/台幣：Yahoo 有直接報價就用；沒有就用「美元/台幣」與「美元對 X」換算（開收盤各自換算）"""
    d = got.get(f"{cur}TWD=X")
    if (d is not None and len(d) > 1) or cur == "USD":
        return d
    t = got.get("USDTWD=X"); q = got.get(f"USD{cur}=X" if cur in USDBASE else f"{cur}USD=X")
    if t is None or q is None:
        return None
    j = t.join(q, suffixes=("_t", "_q"), how="inner")
    if len(j) < 2:
        return None
    f = (lambda a, b: a / b) if cur in USDBASE else (lambda a, b: a * b)
    o = pd.DataFrame(index=j.index)
    o["Open"], o["Close"] = f(j["Open_t"], j["Open_q"]), f(j["Close_t"], j["Close_q"])
    o["High"], o["Low"], o["Volume"] = o[["Open", "Close"]].max(axis=1), o[["Open", "Close"]].min(axis=1), 0
    return o

def _age_min(name):
    try:
        u = json.load(open(f"{OUT}/{name}", encoding="utf-8"))["updated"]
        # 新資料含秒、舊資料只有分鐘，兩種都要能讀。
        fmt = "%Y-%m-%d %H:%M:%S" if len(str(u)) > 16 else "%Y-%m-%d %H:%M"
        return (dt.datetime.now(TZ) - dt.datetime.strptime(u, fmt).replace(tzinfo=TZ)).total_seconds() / 60
    except Exception:
        return 1e9

def markets():
    items = [(g, y, n, sub) for g, L in MK.items() for y, n, sub in L]
    need = [y for _, y, _, _ in items] + [f"USD{c}=X" if c in USDBASE else f"{c}USD=X" for c, _, _ in FXC if c != "USD"]
    got = download(list(dict.fromkeys(need)), "6mo")
    rows = []
    for g, y, n, sub in items:
        d = fx_derive(got, y[:3]) if y.endswith("TWD=X") else got.get(y)
        if d is None or len(d) < 2:
            continue
        x, p = d.iloc[-1], d.iloc[-2]
        rows.append([y, n, g, sub, rr(x.Close), rr(p.Close),
                     [[i.strftime("%Y-%m-%d"), rr(a.Open), rr(a.High), rr(a.Low), rr(a.Close), 0] for i, a in d.tail(90).iterrows()]])
    print(f"金融行情：{len(rows)}/{len(items)} 項")
    if not rows:
        sys.exit("金融行情全部失敗，不更新檔案")
    try:
        old = json.load(open(f"{OUT}/markets.json", encoding="utf-8"))["data"]
    except Exception:
        old = {}
    ex = {}
    for k, fn in (("cg", cg_top), ("fng", fng), ("alt", alt_rates)):  # 其中一項失敗就沿用上次的
        try:
            ex[k] = fn()
        except Exception as e:
            print(k, "失敗：", e); ex[k] = old.get(k)
    write("markets.json", {"items": rows, **ex}, merge=False)
    pubs = ["markets.json"]
    if _age_min("calendar.json") > 50:   # 經濟日曆約每小時更新一次（來源有流量限制，不要太頻繁）
        try:
            calendar(full=False); pubs.append("calendar.json")
        except Exception as e:
            print("行事曆失敗：", e)
    if os.environ.get("GITHUB_REPOSITORY") or os.environ.get("PUB_REMOTE"):
        publish(*pubs)

# ───────────── 三大法人買賣超（上市）、除權息預告、財報日、經濟數據日曆 ─────────────
def chips():
    day = dt.datetime.now(TZ); j = {}
    for _ in range(7):   # 今天還沒公布就往前找最近一個交易日
        d = day.strftime("%Y%m%d")
        try:
            j = jget(f"https://www.twse.com.tw/rwd/zh/fund/T86?response=json&date={d}&selectType=ALLBUT0999")
        except Exception as e:
            print("T86", d, e); j = {}
        if j.get("stat") == "OK" and j.get("data"):
            break
        day -= dt.timedelta(days=1); time.sleep(1.5)
    else:
        raise RuntimeError("T86 近 7 天都沒有資料")
    f = j["fields"]
    ix = lambda k, exact=False: next(i for i, x in enumerate(f) if (x == k if exact else x.startswith(k)))
    iF, iT, iD, iA = ix("外陸資買賣超股數"), ix("投信買賣超股數"), ix("自營商買賣超股數", True), ix("三大法人買賣超股數")
    L = lambda r_, i: int(round((num(r_[i]) or 0) / 1000))   # 股 → 張
    rows = [[r_[0].strip(), r_[1].strip(), L(r_, iF), L(r_, iT), L(r_, iD), L(r_, iA)] for r_ in j["data"]]
    rows = [x for x in rows if any(x[2:])]
    tot = []
    try:
        b = jget(f"https://www.twse.com.tw/rwd/zh/fund/BFI82U?response=json&dayDate={d}&type=day")
        tot = [[x[0], round((num(x[3]) or 0) / 1e8, 2)] for x in b.get("data", [])]   # 買賣差額（億元）
    except Exception as e:
        print("BFI82U", e)
    write("chips.json", {"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", "rows": rows, "total": tot}, merge=False)

def roc_date(x):
    x = str(x).strip()
    if re.fullmatch(r"\d{7}", x):
        return f"{int(x[:3]) + 1911:04d}-{x[3:5]}-{x[5:]}"
    m = re.search(r"(\d{2,3})\D+(\d{1,2})\D+(\d{1,2})", x)
    return f"{int(m[1]) + 1911:04d}-{int(m[2]):02d}-{int(m[3]):02d}" if m else None

def _kind(v):
    v = str(v).strip()
    return ("權息" if "權" in v and "息" in v else "權" if "權" in v else "息") if v and set(v) <= set("除權息") else None

DBG = {}   # 除權息欄位診斷：保留幾筆沒抓到金額的原始資料，寫進 calendar.json 的 dbg（頁面下方「欄位診斷」可展開）

def _pick(it, pats, bad=r"date|日期|增資|increase|subscri|price|價|ratio|率"):
    """依欄位名稱挑數值；排除名稱含日期／增資／價格／比率的欄位，以及長得像民國日期（7 位數）的值"""
    for k, v in it:
        kl = k.lower()
        if any(re.search(p, kl) for p in pats) and not re.search(bad, kl) and not re.fullmatch(r"\d{7}", str(v).strip()):
            n = num(v)
            if n:
                return n

def _ex_generic(arr, mk):  # OpenAPI 的欄位名稱不固定：日期／代號／名稱／權息依「值的樣子」辨識，金額與配股率依欄位名稱
    out = []
    for r_ in arr:
        it = [(k, v) for k, v in r_.items() if isinstance(v, str)]
        date = next((roc_date(v) for _, v in it if re.fullmatch(r"\d{7}|\d{2,3}[年/.\-]\d{1,2}[月/.\-]\d{1,2}日?", v.strip())), None)
        ci = next((n for n, (_, v) in enumerate(it) if re.fullmatch(r"\d{4,6}[A-Z]?", v.strip())), None)
        if not date or ci is None:
            continue
        name = next((v.strip() for _, v in it[ci + 1:] if re.search(r"\D", v) and not _kind(v)), "")
        kind = next((_kind(v) for _, v in it if _kind(v)), "")
        cash = _pick(it, [r"現金股利", r"cash.?div"])
        stock = _pick(it, [r"無償", r"stock.?div", r"bonus", r"free.?share"], bad=r"date|日期|增資|increase|subscri|price|價")
        sp = _pick(it, [r"認購價", r"subscri.*pri", r"pri.*subscri"], bad=r"date|日期")
        sr = _pick(it, [r"增資.*配股率", r"subscri.*(ratio|rate)", r"(ratio|rate).*subscri"], bad=r"date|日期|price|價")
        if cash is None and kind in ("息", "權息") and len(DBG.setdefault(mk + "_raw", [])) < 2:
            DBG[mk + "_raw"].append({k: str(v)[:24] for k, v in r_.items()})
        out.append([date, it[ci][1].strip(), name, kind, cash, stock, mk, [sp, sr] if sp or sr else None])
    return out

def _ex_twse():
    errs, rwd, opn = [], [], []
    try:   # 證交所網頁介面：「權值+息值」通常只有近幾天要除息的才算得出來
        j = jget("https://www.twse.com.tw/rwd/zh/exRight/TWT48U?response=json")
        f = j["fields"]; ix = lambda k: next(i for i, x in enumerate(f) if x.startswith(k))
        iD, iC, iN, iK, iV = ix("資料日期"), ix("股票代號"), ix("股票名稱"), ix("權/息"), ix("權值+息值")
        rwd = [[roc_date(r_[iD]), r_[iC].strip(), r_[iN].strip(), str(r_[iK]).strip(), num(r_[iV]) if str(r_[iK]).strip() == "息" else None, None, "TWSE", None] for r_ in j.get("data", [])]
        rwd = [x for x in rwd if x[0]]
    except Exception as e:
        errs.append(f"rwd {type(e).__name__}:{str(e)[:50]}")
    try:   # OpenAPI：有董事會決議的現金股利，較遠的日期也有
        opn = _ex_generic(jget("https://openapi.twse.com.tw/v1/exchangeReport/TWT48U_ALL"), "TWSE")
    except Exception as e:
        errs.append(f"openapi {type(e).__name__}:{str(e)[:50]}")
    if not rwd and not opn:
        raise RuntimeError(" / ".join(errs) or "沒有資料")
    DBG["twse"] = {"rwd": len(rwd), "openapi": len(opn)}
    base = {(x[0], x[1]): x for x in rwd}
    for x in opn:   # 兩邊都有：以 OpenAPI 為主，缺的金額用 rwd 補
        b = base.get((x[0], x[1]))
        if b and x[4] is None:
            x[4] = b[4]
        base[(x[0], x[1])] = x
    return sorted(base.values())

def _ex_tpex():
    rows = _ex_generic(jget("https://www.tpex.org.tw/openapi/v1/tpex_exright_prepost"), "TPEx")
    if not rows:
        raise RuntimeError("沒有資料")
    return rows

def exdiv_enrich(rows, old_rows, fetch):
    """補上近四季 EPS、股價、上次配息（Yahoo），用來算配息率、殖利率。fetch=False（每小時更新）時沿用上次的數值。
    回傳列格式：[日期, 代號, 名稱, 權/息, 現金股利, 無償配股率, EPS, 股價, 市場, 上次配息, [現增認購價, 現增配股率]]"""
    old = {x[1]: [x[6], x[7], x[9] if len(x) > 9 else None] for x in (old_rows or []) if len(x) >= 9}
    def one(c):
        time.sleep(0.3)
        try:
            t = yf.Ticker(c[0] + (".TWO" if c[1] == "TPEx" else ".TW")); i = t.info or {}
            try:
                dv = t.dividends; last = round(float(dv.iloc[-1]), 4) if len(dv) else None
            except Exception:
                last = None
            return c[0], [i.get("trailingEps"), i.get("currentPrice") or i.get("regularMarketPrice") or i.get("previousClose"), last]
        except Exception:
            return c[0], None
    need = sorted({(x[1], x[6]) for x in rows if x[4] or x[3] in ("息", "權息")}) if fetch else []
    got = dict(pmap(one, need[:500]))
    return [x[:6] + (got.get(x[1]) or old.get(x[1]) or [None, None, None])[:2] + [x[6], (got.get(x[1]) or old.get(x[1]) or [None] * 3)[2], x[7]] for x in rows]

def exdiv():  # 除權除息預告（上市＋上櫃）；回傳 (資料, 失敗訊息)
    out, errs = [], []
    for name, fn in (("上市", _ex_twse), ("上櫃", _ex_tpex)):
        try:
            out += fn()
        except Exception as e:
            errs.append(f"{name}：{str(e)[:120]}")
    if not out:
        raise RuntimeError("；".join(errs))
    return sorted(out), "；".join(errs)

def tw_rules():  # 台股法定申報期限（固定規則，不需連網）
    today = dt.datetime.now(TZ).date(); out = []
    for y in (today.year, today.year + 1):
        for m, d_, note in ((3, 31, "年報／第 4 季財報申報截止"), (5, 15, "第 1 季財報申報截止"), (8, 14, "第 2 季財報申報截止"), (11, 14, "第 3 季財報申報截止")):
            x = dt.date(y, m, d_)
            if today - dt.timedelta(days=1) <= x <= today + dt.timedelta(days=200):
                out.append([x.isoformat(), "TW", "", "台股上市櫃", note])
    for k in range(6):
        y, m = divmod(today.year * 12 + today.month - 1 + k, 12)
        x = dt.date(y, m + 1, 10)
        if x >= today - dt.timedelta(days=1):
            out.append([x.isoformat(), "TW", "", "台股上市櫃", "每月營收公告截止（上個月）"])
    return sorted(out)

def us_earn():  # 精選美股的下次財報日（Yahoo，可能是預估）
    def one(x):
        _, c, n = x; time.sleep(0.3)
        try:
            cal = yf.Ticker(c).calendar
            ed = (cal.get("Earnings Date") if isinstance(cal, dict) else None) or []
            return [[str(d)[:10], "US", c, n, "財報公布（預估）"] for d in list(ed)[:1]]
        except Exception:
            return []
    return sorted(e for rows in pmap(one, [x for x in symbols() if x[0] == "US"]) for e in rows)

def eco():  # 經濟數據日曆：ForexFactory 公開 JSON（本週＋下週）；非官方來源
    out = []
    for w in ("thisweek", "nextweek"):
        try:
            out += jget(f"https://nfs.faireconomy.media/ff_calendar_{w}.json")
        except Exception as e:
            print("經濟日曆", w, e)
    if not out:
        raise RuntimeError("經濟日曆抓不到")
    return [[x.get("date"), x.get("country"), x.get("title"), x.get("impact"), x.get("forecast") or "", x.get("previous") or "", x.get("actual") or ""] for x in out]

def calendar(full=True):
    try:
        old = json.load(open(f"{OUT}/calendar.json", encoding="utf-8"))["data"]
    except Exception:
        old = {}
    d, errs = {}, {}
    DBG.clear()
    try:
        rows, w = exdiv()
        d["exdiv"] = exdiv_enrich(rows, old.get("exdiv"), full)
        if w:
            errs["exdiv"] = w   # 部分來源失敗（例如上櫃）
    except Exception as e:
        print("除權息失敗：", e); d["exdiv"] = old.get("exdiv"); errs["exdiv"] = str(e)[:260]
    try:
        d["eco"] = eco()
    except Exception as e:
        print("經濟日曆失敗：", e); d["eco"] = old.get("eco"); errs["eco"] = str(e)[:160]
    d["tw"] = tw_rules()
    if full or "us" not in old:
        try:
            d["us"] = us_earn()
        except Exception as e:
            print("美股財報日失敗：", e); d["us"] = old.get("us"); errs["us"] = str(e)[:160]
    else:
        d["us"] = old["us"]
    d["errs"] = errs; d["dbg"] = DBG
    if not (d.get("exdiv") or d.get("eco") or d.get("us")):
        raise RuntimeError("行事曆全部失敗")
    write("calendar.json", d, merge=False)

# ───────────── session 模式：盤中常駐（取代 Cloud Run 的 /prefetch 與 /quote） ─────────────
# 時區, 開始（含開盤前 5 分）, 結束（含收盤後 5 分）, 正式開盤（分鐘，當地時間）
MKT = {"TW": ("Asia/Taipei", 535, 815, 540), "US": ("America/New_York", 565, 965, 570)}

def _nth_weekday(year, month, weekday, n):
    d = dt.date(year, month, 1)
    return d + dt.timedelta(days=(weekday - d.weekday()) % 7 + 7 * (n - 1))

def _last_weekday(year, month, weekday):
    d = dt.date(year + (month == 12), month % 12 + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)

def _observed(d):
    """固定日期假日落在週末時的補假：週六→週五、週日→週一。"""
    if d.weekday() == 5:
        return d - dt.timedelta(days=1)
    if d.weekday() == 6:
        return d + dt.timedelta(days=1)
    return d

def _good_friday(year):
    # Anonymous Gregorian computus 算復活節，再往前 2 天
    a, b, c = year % 19, year // 100, year % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    mm = (a + 11 * h + 22 * l) // 451
    month, day = (h + l - 7 * mm + 114) // 31, (h + l - 7 * mm + 114) % 31 + 1
    return dt.date(year, month, day) - dt.timedelta(days=2)

def us_holiday(d):
    """美股（NYSE）休市日。台股假日不硬編（農曆/補假易錯），靠 session 的『無今日資料』偵測。"""
    y = d.year
    fixed = [_observed(dt.date(y, 1, 1)), _observed(dt.date(y, 6, 19)),
             _observed(dt.date(y, 7, 4)), _observed(dt.date(y, 12, 25))]
    if d.month == 12 and d.day == 31 and dt.date(y + 1, 1, 1).weekday() == 5:
        return True  # 元旦週六，12/31 補假
    floating = [_nth_weekday(y, 1, 0, 3),    # MLK
                _nth_weekday(y, 2, 0, 3),    # Presidents
                _good_friday(y),
                _last_weekday(y, 5, 0),      # Memorial
                _nth_weekday(y, 9, 0, 1),    # Labor
                _nth_weekday(y, 11, 3, 4)]   # Thanksgiving
    return d in fixed or d in floating

def us_early_close(d):
    """美股提早 13:00 收盤日：感恩節隔日、平安夜、7/3（落在交易日且非假日時）。"""
    if d.weekday() >= 5 or us_holiday(d):
        return False
    return (d == _nth_weekday(d.year, 11, 3, 4) + dt.timedelta(days=1)
            or (d.month, d.day) in ((12, 24), (7, 3)))

def market_state(mk, now=None):
    tz, a, b, _ = MKT[mk]
    n = now or dt.datetime.now(ZoneInfo(tz)); m = n.hour * 60 + n.minute
    if n.weekday() >= 5: return "closed", 0
    if mk == "US":
        if us_holiday(n.date()): return "closed", 0
        if us_early_close(n.date()): b = 13 * 60 + 5  # 13:00 收盤 + 5 分緩衝
    if m < a: return "before", a - m
    return ("open", 0) if m <= b else ("closed", 0)

PUB = {}

def _git(d, *a, check=True):
    p = subprocess.run(["git", *a], cwd=d, capture_output=True, text=True)
    if check and p.returncode:
        tok = os.environ.get("GH_TOKEN", "\0")
        raise RuntimeError(f"git {a[0]} 失敗：{p.stderr.strip()[:200]}".replace(tok, "***"))
    return p

def publish(*names):
    """把 OUT/live.json 推到 data 分支（只換指定檔案，分支維持 1 個 commit）。

    session 內記住上次成功 push 的 commit，下一輪直接以它為 base，不必每 30 秒重新 fetch。
    仍用 --force-with-lease 保護競態：若 daily/markets 等其他流程搶先更新 data 分支，lease 會失敗，
    這時才清除快取、重新 fetch 最新分支再換檔重試，不會覆蓋其他流程剛更新的檔案。
    """
    d = PUB.get("dir")
    if not d:
        url = os.environ.get("PUB_REMOTE") or f"https://x-access-token:{os.environ['GH_TOKEN']}@github.com/{os.environ['GITHUB_REPOSITORY']}.git"
        d = PUB["dir"] = tempfile.mkdtemp(prefix="livepub_")
        for a in (("init", "-q", "-b", "data"), ("remote", "add", "origin", url),
                  ("config", "user.name", "stock-bot"), ("config", "user.email", "stock-bot@users.noreply.github.com")):
            _git(d, *a)
    msg = "data live " + dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for attempt in range(8):
        base = PUB.get("base")
        if base:
            if _git(d, "checkout", "-q", "-f", "-B", "data", base, check=False).returncode:
                base = None; PUB.pop("base", None)  # 本地物件遺失（例如暫存目錄被清）：改走 fetch
        if not base and "base" not in PUB:
            if _git(d, "fetch", "-q", "--depth=1", "origin", "data", check=False).returncode == 0:
                base = _git(d, "rev-parse", "FETCH_HEAD").stdout.strip()
                PUB["base"] = base
                _git(d, "checkout", "-q", "-f", "-B", "data", "FETCH_HEAD")
            else:  # data 分支還不存在：第一次發佈，整個輸出資料夾一起放上去
                shutil.copytree(OUT, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))
        for name in names or ("live.json",):
            shutil.copyfile(f"{OUT}/{name}", f"{d}/{name}")
        _git(d, "add", "-A")
        if base and _git(d, "diff", "--cached", "--quiet", check=False).returncode == 0:
            return
        _git(d, "commit", "-q", *(["--amend"] if base else []), "-m", msg)
        push = _git(d, "push", f"--force-with-lease=data:{base}" if base else "--force", "origin", "data", check=False)
        if push.returncode == 0:
            PUB["base"] = _git(d, "rev-parse", "HEAD").stdout.strip()  # 下一輪直接用，不必 fetch
            return
        err = (getattr(push, "stderr", "") or getattr(push, "stdout", "") or "").strip()
        tok = os.environ.get("GH_TOKEN", "\0")
        print(f"publish push 失敗（第 {attempt + 1} 次）：{err[:300].replace(tok, '***')}")
        if "protected" in err or "GH013" in err or "ruleset" in err.lower():
            raise RuntimeError("push 被 branch protection/ruleset 擋下：請確認 ruleset 只套用 main，不要套用到 data 分支（發佈需要 force-with-lease）")
        PUB.pop("base", None)  # 被別的流程搶先更新了 data 分支：下一圈重新 fetch 再來
        time.sleep(1 + attempt + random.random() * 3)  # 隨機退避，避免多分片同步重試再撞車
    raise RuntimeError("push 失敗：data 分支被同時更新，重試 8 次仍失敗")

def _out(again):
    # 接力只由 shard 0 觸發 workflow 的 gh workflow run（一次啟動完整 3 分片 matrix）；
    # shard 1/2 即使超時也寫 again=false 直接結束，等 shard 0 接力啟動的新 matrix 補上自己的分片。
    if again and not _relay_allowed():
        index, count = _shard_env()
        print(f"分片 {index}/{count} 超時結束：接力只由 shard 0 觸發，本分片不 dispatch")
        again = False
    f = os.environ.get("GITHUB_OUTPUT")
    if f:
        with open(f, "a") as fh: fh.write(f"again={'true' if again else 'false'}\n")
    print("接力下一個 session" if again else "session 結束")

def _live_interval():
    """session 抓取間隔（秒）：預設 30；workflow 目前仍傳 LIVE_INTERVAL=60（Muse 無 workflows 權限），
    因此有效值上限設為 30，讓既有 workflow 不需修改就能提高頻率。之後 workflow 若改成更小的值會照用，
    若改大於 30 仍會被上限擋住——要放寬需同步改這裡。"""
    try:
        v = int(os.environ.get("LIVE_INTERVAL", 30))
    except (TypeError, ValueError):
        v = 30
    return max(10, min(v, 30))

def session(mk):
    global _IN_SESSION
    prev, _IN_SESSION = _IN_SESSION, True   # 分片只在 session 模式生效（見 _shard）
    try:
        return _session_loop(mk)
    finally:
        _IN_SESSION = prev

def _session_loop(mk):
    interval = _live_interval()
    max_sec = int(os.environ.get("SESSION_MAX_MIN", 335)) * 60   # GitHub 單一 job 上限 6 小時：超過就交棒給下一個 session
    t_start, fails, holiday = time.time(), 0, 0
    print(f"session 開始：{mk}，每 {interval} 秒一輪，單次最長 {max_sec // 60} 分鐘")
    while True:
        st, wait = market_state(mk)
        if st == "before" and wait <= 10:
            print(f"距離開盤前緩衝還有 {wait} 分鐘，等待"); time.sleep(30); continue
        if st != "open":
            print("目前休市"); return _out(False)
        t0, ok = time.time(), False
        try:
            stat = live(mk)
            t_live = time.time() - t0
            if stat["n"]:
                publish(stat.get("file") or "live.json"); ok = True; fails = 0
                print(f"[{dt.datetime.now(TZ):%H:%M:%S}] 發佈完成：{stat['n']} 檔，其中今天有新 K 棒 {stat['today']} 檔，"
                      f"耗時 {time.time() - t0:.0f} 秒（抓取 {t_live:.0f}＋發佈 {time.time() - t0 - t_live:.0f}）", flush=True)
                now = dt.datetime.now(ZoneInfo(MKT[mk][0]))
                # 休市日判斷：開盤 20 分鐘後，連續 4 輪幾乎沒有股票有今天的資料 → 疑似國定假日。
                # 只在資料來源可靠時才判斷：台股的 Yahoo 資料盤初會延遲十幾分鐘（今天的 K 棒還沒出現），
                # 用它判斷會把正常交易日誤判成休市而提早結束；即時報價（mis／fugle）和美股 Yahoo 沒有這個問題。
                if now.hour * 60 + now.minute - MKT[mk][3] >= 20 and stat["n"] >= 20 and (stat.get("src") in ("mis", "fugle") or mk == "US"):
                    holiday = holiday + 1 if stat["today"] / stat["n"] < 0.05 else 0
                    if holiday >= 4:
                        print("連續 4 輪都沒有今天的資料，判斷為休市日，結束"); return _out(False)
            else:
                n_ = dt.datetime.now(ZoneInfo(MKT[mk][0])); pre = n_.hour * 60 + n_.minute < MKT[mk][3] + 1
                ok = pre   # 開盤前還沒有成交價：不算失敗，維持原本的抓取間隔
                print("開盤前還沒有成交資料" if pre else "這一輪沒有抓到任何資料", flush=True)
        except Exception as e:
            print("這一輪失敗：", repr(e), flush=True)
        if not ok:
            fails += 1
        wait_s = interval * (2 ** min(fails, 3)) if fails else interval   # 連續失敗（例如被 Yahoo 限流）就拉長間隔
        wait_s = max(wait_s - (time.time() - t0), 0)
        if time.time() + wait_s - t_start > max_sec:
            print("已達單次 session 上限"); return _out(market_state(mk)[0] == "open")
        time.sleep(wait_s)

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    mode = argv[0]
    if _non_session_skip(mode):
        # workflow 的 matrix 對所有模式都展開 3 個 job；非 session 只准 shard 0 執行，
        # 其餘分片直接結束、不抓取也不 publish，避免 daily/universe 等被 ×3 互相覆蓋。
        index, count = _shard_env()
        print(f"非 session 模式（{mode}）不分片：shard {index}/{count} 直接結束，不抓取、不發佈（只由 shard 0 執行）")
        return 0
    if mode == "session":
        return session(argv[1] if len(argv) > 1 else "TW")
    if mode in ("history", "daily", "universe", "symbols"):
        sync_watchlist()
    {"history": lambda: save_history(fetch("8mo")), "markets": markets, "chips": chips, "calendar": calendar, "live": live, "daily": daily,
     "universe": universe, "symbols": lambda: universe("TW")}[mode]()
    # 發佈競態修正：非 session 模式也走 publish() 的 lease 邏輯，只換本次寫出的檔案，
    # 不用 workflow 把整個 pub/ 快照 force push（會覆蓋 markets/session 剛更新的檔案）。
    # markets 模式已在 markets() 內發佈；session 每分鐘自行發佈。
    if mode != "markets" and WRITTEN and (os.environ.get("PUB_REMOTE") or
            (os.environ.get("GITHUB_REPOSITORY") and os.environ.get("GH_TOKEN"))):
        publish(*dict.fromkeys(WRITTEN))
    return 0

if __name__ == "__main__":
    sys.exit(main())
