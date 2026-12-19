"""同一輪行情直接產生報表，不讀舊 results。"""
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import os
import time

from lxml import html
import pandas as pd
import requests
import yfinance as yf
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from scan_stocks import MACD, main_category, liquid
from momentum_scan import MOM, draft

TZ = ZoneInfo("Asia/Taipei")
FIELDS = ["Open", "High", "Low", "Close", "Volume"]


def universe(mode, suffix):
    response = requests.get("https://isin.twse.com.tw/isin/C_public.jsp",
                            params={"strMode": mode}, timeout=60)
    response.raise_for_status()
    rows = html.fromstring(response.content.decode("cp950", errors="replace")).xpath("//tr")
    codes = set()
    for row in rows:
        cells = row.xpath("./td")
        if len(cells) >= 6 and cells[5].text_content().strip() == "ESVUFR":
            code = cells[0].text_content().split()[0]
            if code.isdigit():
                codes.add(code + suffix)
    if not codes:
        raise RuntimeError(f"ISIN 清單空白，市場 {mode}")
    return sorted(codes)


def extract(data, symbol):
    if isinstance(data.columns, pd.MultiIndex):
        if symbol not in data.columns.get_level_values(0):
            return pd.DataFrame()
        data = data[symbol]
    if not set(FIELDS).issubset(data.columns):
        return pd.DataFrame()
    data = data[FIELDS].dropna().sort_index().copy()
    if not data.empty and data.index.tz is not None:
        data.index = data.index.tz_convert(TZ).tz_localize(None)
    return data[~data.index.duplicated(keep="last")]


def download(batch, interval):
    period = "5y" if interval == "1d" else "60d"
    output = {}
    for attempt in range(3):
        missing = [s for s in batch if s not in output]
        if not missing:
            break
        if attempt:
            time.sleep(2**attempt)
        try:
            raw = yf.download(missing, period=period, interval=interval,
                              group_by="ticker", threads=6, progress=False,
                              auto_adjust=True, timeout=20)
        except Exception as exc:
            print(interval, type(exc).__name__, str(exc)[:120])
            continue
        for symbol in missing:
            frame = extract(raw, symbol)
            if not frame.empty:
                output[symbol] = frame
    return output


def four_hours(hour):
    if hour.empty:
        return hour
    return hour.resample("4h").agg({"Close":"last", "High":"max"}).dropna()


def scan(symbols):
    groups = {key: [] for key in MACD + MOM}
    failures, dates = [], []
    def cap(symbol):
        try:
            value = yf.Ticker(symbol).info.get("marketCap")
            if not value:
                raise ValueError("缺少市值")
            return float(value)
        except Exception:
            failures.append((symbol, "市值缺失，無法確認頂背離"))
            return 0
    for i in range(0, len(symbols), 40):
        batch = symbols[i:i+40]
        print(f"{i+1}–{i+len(batch)} / {len(symbols)}", flush=True)
        daily = download(batch, "1d")
        hourly = download([s for s, df in daily.items() if liquid(df)], "1h")
        for symbol in batch:
            if symbol not in daily:
                failures.append((symbol, "日線下載失敗"))
                continue
            df = daily[symbol]
            dates.append(df.index[-1].date())
            h4 = four_hours(hourly.get(symbol, pd.DataFrame()))
            if liquid(df):
                if h4.empty:
                    failures.append((symbol, "小時線缺失，僅判斷可用條件"))
                key = main_category(df, h4)
                if key:
                    groups[key].append(symbol)
            for key in draft(symbol, df, h4, cap):
                groups[key].append(symbol)
    if not dates:
        raise RuntimeError("沒有可用日線")
    return groups, failures, max(dates)


def report(groups, failures, date, now, folder, slot):
    folder.mkdir(exist_ok=True, parents=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "台股選股"
    ws.freeze_panes = "A3"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["F"].width = 4
    for start, keys, name, color, tint in [
        (1, MACD, f"主要版  MACD   ｜   最新日線 {date}", "163958", "E7F1FB"),
        (7, MOM, f"初稿版  Momentum   ｜   執行 {now:%Y-%m-%d %H:%M} 台灣時間   ｜   資料異常 {len(failures)} 筆", "11685E", "E2F4EF")]:
        ws.merge_cells(start_row=1, start_column=start, end_row=1, end_column=start+len(keys)-1)
        ws.cell(1,start,name)
        for col, key in enumerate(keys, start):
            ws.column_dimensions[get_column_letter(col)].width = 25 if col <= 5 else 21
            ws.cell(2,col,key)
            for row, symbol in enumerate(sorted(set(groups[key])),3):
                cell = ws.cell(row,col,symbol.split(".")[0])
                cell.number_format = "@"
                cell.alignment = Alignment(horizontal="center")
                if row % 2:
                    cell.fill = PatternFill("solid",fgColor=tint)
            for row in (1,2):
                cell = ws.cell(row,col)
                cell.fill = PatternFill("solid",fgColor=color if row==1 else tint)
                cell.font = Font(bold=True,color="FFFFFF" if row==1 else color,size=12 if row==1 else 11)
                cell.alignment = Alignment(horizontal="center",vertical="center")
    ws.row_dimensions[1].height = 32
    ws.row_dimensions[2].height = 27
    for stem in ("latest", f"{now:%Y-%m-%d}", f"{now:%Y-%m-%d}_{slot}"):
        wb.save(folder / (stem+".xlsx"))
    errors = pd.DataFrame([(s.split(".")[0],msg) for s,msg in failures], columns=["股票代碼","原因"])
    for stem in ("latest", f"{now:%Y-%m-%d}_{slot}"):
        errors.to_excel(folder / f"failcodes_{stem}.xlsx",index=False)


if __name__ == "__main__":
    now = datetime.now(TZ)
    slot = {"0 23 * * 0-4":"0700", "0 8 * * 1-5":"1600"}.get(os.getenv("SCHEDULE"),now.strftime("manual_%H%M%S"))
    symbols = universe(2, ".TW") + universe(4, ".TWO")
    groups, failures, date = scan(symbols)
    print({k:len(v) for k,v in groups.items()}, "異常",len(failures))
    if failures:
        print("::warning::有資料缺失，請查看 failcodes_latest.xlsx")
    report(groups, failures, date, now, Path("results"), slot)
