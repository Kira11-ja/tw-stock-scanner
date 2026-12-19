import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
import numpy as np
from openpyxl import load_workbook

from combine_results import (pd, datetime, Path, report, MACD, MOM, liquid,
                             extract, draft, main_category, four_hours)


def sample():
    c = np.arange(1., 801.)
    return pd.DataFrame(dict(Open=c, High=c+1, Low=c-1, Close=c, Volume=1_000_000),
                        index=pd.bdate_range("2022-01-03", periods=len(c)))


class Tests(unittest.TestCase):
    def test_liquidity(self):
        df = sample().tail(3).copy()
        df["Close"] = 10
        df["Volume"] = [1,1,1_000_000]
        self.assertTrue(liquid(df))
        self.assertFalse(liquid(df,True))
        df["Close"], df["Volume"] = 60, 500_000
        self.assertTrue(liquid(df))
        self.assertFalse(liquid(df,True))
        df["Volume"] = 1_000_000
        self.assertTrue(liquid(df,True))

    def test_draft(self):
        df = sample()
        self.assertEqual(draft("2330.TW", df, pd.DataFrame(), None),[MOM[1]])
        df["Volume"] = 1
        self.assertEqual(draft("2330.TW", df, pd.DataFrame(), None),[])
        self.assertEqual(draft("8299.TWO", df, pd.DataFrame(), None),[MOM[1]])

    def test_categories(self):
        df = sample()
        def series(*values):
            return pd.Series([values[0]]*30 + list(values))
        for i, week, day, hour in [
            (0,-1,series(-5,-1,-1,-1),None),
            (1,-1,series(-2,-1),None),
            (2,1,series(1,2),series(1,2)),
            (3,1,series(1,2),series(-2,-1)),
            (4,1,series(1,2),None)]:
            daily = df.copy()
            if i==0:
                daily.iloc[-1,daily.columns.get_loc("Close")] = 780
            with patch("scan_stocks.dif",side_effect=[series(1),series(week),day,hour]):
                self.assertEqual(main_category(daily,df if hour is not None else pd.DataFrame()),MACD[i])

    def test_data(self):
        df = sample()
        data = pd.concat({"2330.TW":df},axis=1)
        self.assertTrue(extract(data,"2330.TW").equals(df))
        df.index = pd.date_range("2026-01-01 09:00", periods=len(df), freq="h")
        self.assertEqual(four_hours(df).Close.iat[0],3)

    def test_report(self):
        groups = {k:[] for k in MACD+MOM}
        groups[MACD[0]] = ["2330.TW","0123.TW"]
        groups[MOM[-1]] = ["8299.TWO"]
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            for hour in [7,16]:
                report(groups,[], "2026-12-18",datetime(2026,12,21,hour),p,f"{hour:02d}00")
            self.assertTrue((p/"2026-12-21_0700.xlsx").exists())
            self.assertTrue((p/"2026-12-21_1600.xlsx").exists())
            ws = load_workbook(p/"latest.xlsx").active
            self.assertEqual([ws[k].value for k in ["A3","A4","F3","M3"]],["0123","2330",None,"8299"])
            self.assertIn("16:00",ws["G1"].value)
