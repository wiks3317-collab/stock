# 金融資訊儀表板

一頁掌握台股、美股與全球市場的儀表板，資料由 GitHub Actions 全自動抓取更新，不需手動維護。

👉 **線上使用：https://wiks3317-collab.github.io/stock/**

## 功能

- **台股 / 美股**：全市場熱門排行、自選股、產業分類、三大法人買賣超
- **個股詳情**：K 線圖、公司資訊、除權息、相關新聞（Google 新聞 + Yahoo Finance RSS 交叉整理、去重）
- **匯率 / 加密貨幣 / 全球市場**：主要貨幣、加密資產與全球指數行情
- **行事曆**：除權息預告、財報日與經濟數據日曆
- 盤中即時報價約每分鐘更新，畫面會標示資料來源與抓取時間

## 技術

- 前端：`index.html` 單頁，部署於 GitHub Pages（舊連結 `stock.html` 會自動轉址到首頁）
- 資料：`fetch_data.py`（Python + yfinance / pandas）抓取行情，由 GitHub Actions 排程執行——盤中常駐 session 每分鐘更新即時報價，收盤後更新 K 線、股利與新聞
- 資料檔發布在 `data` 分支，前端直接讀取，不需重新部署網站
- 精選名單可透過 `watchlist.json` 自行編輯

> 資料來源為 Yahoo Finance 等公開來源，可能有延遲，僅供參考，不構成投資建議。
