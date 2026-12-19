# 台股選股｜MACD 與初稿並排

## 第一次部署

只在新建的台股 Repository 操作。公開專案的程式、日誌與選股檔均可被他人讀取。

1. 解壓縮後，在 GitHub 新台股專案首頁用 Add file → Upload files，選取 scan_stocks.py、momentum_scan.py、combine_results.py、test_scanner.py、requirements.txt。提交到預設分支根目錄。保留既有 README.md 也能執行。
2. 選 Add file → Create new file，名稱填入 `.github/workflows/daily-scan.yml`，貼上壓縮檔內同路徑的文字內容後提交。若用 GitHub Desktop，複製整份專案至新台股專案的本機目錄，含 .github 資料夾，確認後 Commit 與 Push 即可，不需重複上傳。
3. Actions → Taiwan Stock Scanner → Run workflow，選預設分支。成功後開啟 results/latest.xlsx 及 results/failcodes_latest.xlsx。若推送出現 403，請確認該專案允許 Actions 寫入 contents，且分支規則允許 bot 推送。無需設定 Google Sheets 或個人 Token。

## 執行與檔案

台灣時間週一至週五 07:00、16:00 排程，實際開始時間可能延後。未排除休市日。以執行當下能取得的最新 K 線計算，盤前通常是前一個交易日。標題列的最新日線為本批資料的最大日期，個別股票可能較早。月線、週線沿用 Colab，包含尚未走完的週期。1 小時資料按台灣時間午夜起每四小時分組。

- results/latest.xlsx 和 YYYY-MM-DD.xlsx 記錄最近一次成功執行，日期用台灣執行日。
- YYYY-MM-DD_0700.xlsx 和 YYYY-MM-DD_1600.xlsx 各自留存，手動執行另存 manual_HHMMSS。
- failcodes_latest.xlsx 和 failcodes_日期_時段.xlsx 列出日線、小時線或市值缺失。資料不足以計算指標、未符合條件的股票不列入失敗。
- 兩套策略共用同一批行情，直接輸出單一工作表。缺少單一市場清單或日線全部失敗時停止，不更新結果。部分失敗時仍輸出並在標題及 Actions 提示，請查看異常檔。

## 策略範圍

使用證交所 ISIN 上市與上櫃 ESVUFR 清單，Yahoo Finance 還原股價。Excel 代碼為文字，保留前導零。

- A–E 主要版。月 DIF 正值，週線分流，依序取底背離、回升、機會入場、重新起漲、空中加油的首個命中。最近三根日 K 中任一根成交量至少 100 萬股，或收盤價乘成交股數至少 3,000 萬元即可。MACD 採 12、26、9。金叉狀態指 DIF 高於訊號線。
- F 留白。G–J 強勢股含上市、上櫃。K–M 底背離、持續走升、頂背離僅上市。初稿嚴格流動性檢查依原碼只套用上市股，最近三根日 K 每天兩項門檻皆須達標。上櫃強勢股不做此檢查。初稿強勢股使用最近 200 根可用日 K。
- 初稿去重順序為強勢股、底背離、持續走升。頂背離獨立保留，日線或四小時命中且市值大於新台幣 1,000 億元。兩版間允許同一股票重複。各欄獨立排列，同一列無配對關係。

## 本機驗證

使用 Python 3.12，在專案根目錄執行下列命令。最後一行會下載全市場行情並產生報表。

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python combine_results.py
```
