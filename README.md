# 金融資訊儀表板

一頁掌握台股、美股與全球市場的儀表板，資料由 GitHub Actions 全自動抓取更新，不需手動維護。

👉 **線上使用：https://wiks3317-collab.github.io/stock/**

## 功能

- **台股 / 美股**：全市場熱門排行、自選股、產業分類、三大法人買賣超
- **個股詳情**：K 線圖、公司資訊、除權息、相關新聞（Google 新聞 + Yahoo Finance RSS 交叉整理、去重）
- **匯率 / 加密貨幣 / 全球市場**：主要貨幣、加密資產與全球指數行情
- **行事曆**：除權息預告、財報日與經濟數據日曆
- 盤中即時報價精選名單約每 30–60 秒更新（精選優先循序抓取、其他名單輪替；可選 3 分片平行加速，見文末），畫面會標示資料來源與抓取時間

## 技術

- 前端：`index.html` 單頁，部署於 GitHub Pages（舊連結 `stock.html` 會自動轉址到首頁）
- 資料：`fetch_data.py`（Python + yfinance / pandas）抓取行情，由 GitHub Actions 排程執行——盤中常駐 session 約每 30 秒更新即時報價，收盤後更新 K 線、股利與新聞
- 資料檔發布在 `data` 分支，前端直接讀取，不需重新部署網站
- 精選名單可透過 `watchlist.json` 自行編輯

> 資料來源為 Yahoo Finance 等公開來源，可能有延遲，僅供參考，不構成投資建議。

## 自訂精選名單（watchlist.json）

在 repo 根目錄建立 `watchlist.json` 即可自訂精選名單；沒有這個檔案時，網站與抓取程式會改用 `index.html` 內建的 RAW 名單。格式如下（市場 → 大分類 → 子分類 → 股票清單，每檔寫「代號 名稱」，清單可用逗號分隔字串或陣列）：

```json
{
  "TW": {
    "電子": {
      "晶圓製造": "2330 台積電,2303 聯電",
      "IC 設計": ["2454 聯發科", "3034 聯詠"]
    },
    "金融": {
      "金控": "2881 富邦金,2882 國泰金"
    }
  },
  "US": {
    "科技": {
      "AI 晶片": "NVDA NVIDIA,AMD AMD"
    }
  }
}
```

注意：

- 建立後，`symbols` / `daily` 等排程會把 `watchlist.json` 同步到 `data` 分支，網站改讀這份名單，**完全取代**內建 RAW 名單（不是合併）。所以內容要寫完整想要的全部名單，不要只寫新增的幾檔。
- 代號寫法：台股寫數字代號（如 `2330`，上櫃股票程式會自動判斷 `.TWO`），美股寫 ticker（如 `NVDA`，含 `.` 的如 BRK.B 請寫 `BRK-B`）。
- JSON 格式錯誤時程式會忽略並沿用內建名單，排程 log 會印出原因。

## 開發

- 純函數單元測試（不連網、不需安裝套件）：`python3 -m unittest discover -s tests`
- 資料日期格式為 `YYYY-MM-DD`（舊資料的 `mm-dd` 前端仍可讀）。

## 盤中即時報價與分片（選用）

證交所 MIS 對單一 IP 節流很嚴（一次約 60 檔、連續批次常被擋），所以 session 採循序單路抓取：精選名單先抓、其他名單輪替，任一批失敗就停止本輪、不硬打。單一 session 下精選約每 30–60 秒更新、其他名單輪替約 5 分鐘一輪；MIS 取得精選不到一半時才用 Yahoo 輪替補缺（Yahoo 台股延遲約 20 分鐘，僅備援）。

第二路來源（選用）：[Fugle 富果行情 API](https://developer.fugle.tw/pricing) 免費基本方案日內行情 60 次/分鐘（一檔一次）。程式已支援：有 `FUGLE_API_KEY` 時，每輪在 MIS 之後補抓 MIS 缺口（精選缺口優先、其他名單輪替，每輪預設最多 40 檔、滾動一分鐘最多 55 次自我節流），兩路不重複抓、產能相加；沒有金鑰時完全不啟用。啟用步驟：①到 Fugle 註冊會員並申請行情 API Key；②GitHub repo → Settings → Secrets and variables → Actions 新增 `FUGLE_API_KEY`；③`.github/workflows/stock-data.yml`「執行」步驟的 `env:` 加一行 `FUGLE_API_KEY: ${{ secrets.FUGLE_API_KEY }}`。金鑰只放在 Secrets，不要寫進程式或 repo。付費方案額度較高時可用 `FUGLE_PER_ROUND`／`FUGLE_PER_MIN` 環境變數調高上限。

想再提高頻率，可把 session 分成 3 個平行分片（不同 runner = 不同 IP，各抓 1/3 名單，全部約每 1–2 分鐘更新）。程式已支援，前端會自動合併 `live.json` 與 `live-0..2.json`（ft 新者優先），只需手動改 `.github/workflows/stock-data.yml`：

1. job 加 matrix 分片，並把分片編號傳給程式：

   ```yaml
   jobs:
     run:
       strategy:
         fail-fast: false
         matrix:
           shard: [0, 1, 2]
       env:
         SHARD_INDEX: ${{ matrix.shard }}
         SHARD_COUNT: "3"
   ```

   非 session 模式（daily/universe 等）不要分片：可用條件讓 matrix 只在 session 觸發時展開，或在「決定模式」步驟依模式把 `SHARD_COUNT` 寫入 `$GITHUB_ENV`（session 才設 3、其餘設 1），matrix 固定 3 個 job、非 session 時只有 shard 0 實際執行、其餘直接結束。

2. concurrency 群組要帶分片編號，否則 3 個分片會互相排隊取代：

   ```yaml
   concurrency:
     group: ${{ ... }}-${{ matrix.shard }}
   ```

   （把原本的 group 字串後面接上 `-${{ matrix.shard }}` 即可；非 session 模式同樣帶編號不影響。）

3. 接力（session 超過 6 小時）維持原邏輯即可：`gh workflow run` 會一次啟動 3 個分片 job，各自接力自己的分片。

注意：3 分片 = Actions 用量約 3 倍；分片檔 `live-0..2.json` 會留在 data 分支，之後若改回單 session，前端仍會讀到舊分片檔但以 ft 新者優先，不影響正確性（想清掉可手動刪 data 分支的檔案）。
