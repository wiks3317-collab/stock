# 金融資訊儀表板

一頁掌握台股、美股與全球市場的儀表板，資料由 GitHub Actions 全自動抓取更新，不需手動維護。

👉 **線上使用：https://wiks3317-collab.github.io/stock/**

## 功能

- **台股 / 美股**：全市場熱門排行、自選股、產業分類、三大法人買賣超
- **個股詳情**：K 線圖、公司資訊、除權息、相關新聞（Google 新聞 + Yahoo Finance RSS 交叉整理、去重）
- **匯率 / 加密貨幣 / 全球市場**：主要貨幣、加密資產與全球指數行情
- **行事曆**：除權息預告、財報日與經濟數據日曆
- 盤中即時報價已啟用 3 分片平行抓取：精選名單約每 30–60 秒更新、其他名單輪替約 1–2 分鐘一輪（受證交所 MIS 節流影響，實際以畫面標示的抓取時間為準），畫面會標示資料來源與抓取時間

## 技術

- 前端：`index.html` 單頁，部署於 GitHub Pages（舊連結 `stock.html` 會自動轉址到首頁）
- 資料：`fetch_data.py`（Python + yfinance / pandas）抓取行情，由 GitHub Actions 排程執行——盤中常駐 session 以 3 分片平行抓取即時報價（精選名單約每 30–60 秒更新、其他名單輪替約 1–2 分鐘一輪），收盤後更新 K 線、股利與新聞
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

## 盤中即時報價與分片（已啟用）

證交所 MIS 對單一 IP 節流很嚴（一次約 60 檔、連續批次常被擋），所以盤中 session 已啟用 3 分片平行抓取（`.github/workflows/stock-data.yml` 的 matrix `shard: [0, 1, 2]`，不同 runner = 不同 IP，各抓 1/3 名單，分別寫 `live-0.json`～`live-2.json`，前端自動合併、以 ft 新者優先）。每個分片內仍是循序單路抓取：精選名單先抓、其他名單輪替，任一批失敗就停止本輪、不硬打。目前頻率：精選名單約每 30–60 秒更新、其他名單輪替約 1–2 分鐘一輪（受 MIS 節流影響，實際以畫面標示的抓取時間為準）；MIS 取得精選不到一半時才用 Yahoo 輪替補缺（Yahoo 台股延遲約 20 分鐘，僅備援）。美股 session 同樣依分片切分精選與其他名單，不會 3 片各抓全部。

分片只在 session 模式生效：workflow 的 matrix 對所有模式都會展開 3 個 job，但程式內建止血——非 session 模式（daily/universe/symbols/live 等）只有 shard 0 完整執行一次（忽略 `SHARD_COUNT`、抓完整名單），shard 1/2 直接結束、不抓取也不發佈，避免同一份資料被 ×3 互相覆蓋。concurrency 群組帶分片編號（`...-${{ matrix.shard }}`），3 個分片不會互相排隊取代。

接力（session 超過 6 小時上限、盤還沒收）只由 shard 0 觸發：程式只有 shard 0 會輸出 `again=true`，workflow 的 `gh workflow run` 一次啟動完整的 3 分片 matrix；shard 1/2 超時直接結束、等接力啟動的新 matrix 補上自己的分片，不會變成 3×3＝9 個 job。

第二路來源：[Fugle 富果行情 API](https://developer.fugle.tw/pricing) 免費基本方案日內行情 60 次/分鐘（一檔一次）。workflow 只把 `FUGLE_API_KEY` 傳給 shard 0（免費額度是同一把金鑰共用，3 個分片同時打會超額），所以覆蓋不對稱：只有 shard 0 負責的那 1/3 名單能在 MIS 之後用 Fugle 補缺口（精選缺口優先、其他名單輪替，每輪預設最多 40 檔、滾動一分鐘最多 55 次自我節流，兩路不重複抓）；shard 1/2 的 2/3 名單只靠 MIS（MIS 取得精選不到一半時才有 Yahoo 備援），MIS 被節流時這兩片的更新可能比 shard 0 慢，這是預期現象、不是故障。金鑰只放在 GitHub Secrets（Settings → Secrets and variables → Actions 的 `FUGLE_API_KEY`），不要寫進程式或 repo；沒有設定金鑰時 Fugle 完全不啟用。付費方案額度較高時可用 `FUGLE_PER_ROUND`／`FUGLE_PER_MIN` 環境變數調高上限，若要讓 3 個分片都用 Fugle，需先確認方案額度夠 3 路共用。

> ⚠️ **請手動取消舊的單 session（若還在跑）**：分片上線前啟動的舊 session 沒有分片編號、寫的是 `live.json`，concurrency 群組也與新分片不同，不會被新 session 自動取代。若 Actions 裡還有舊單 session 在跑，請手動取消它，避免與 3 分片同時抓取加重 MIS 節流、並覆蓋 `live.json`；之後的 session 由排程與接力以 3 分片啟動即可。

注意：3 分片 = Actions 用量約 3 倍；分片檔 `live-0..2.json` 會留在 data 分支，之後若改回單 session，前端仍會讀到舊分片檔但以 ft 新者優先，不影響正確性（想清掉可手動刪 data 分支的檔案）。
