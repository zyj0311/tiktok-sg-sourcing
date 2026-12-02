"""Daily keyword trend snapshot. Google Trends is a normalized search-interest signal,
not TikTok Shop sales or product GMV. pytrends is an unofficial client and may break."""
from pathlib import Path
from datetime import datetime, timezone
import time
import pandas as pd
from pytrends.request import TrendReq

ROOT = Path(__file__).resolve().parents[1]
keywords = pd.read_csv(ROOT / "data" / "keywords.csv")
out = ROOT / "data" / "trend_snapshots.csv"
pytrends = TrendReq(hl="en-SG", tz=480, timeout=(10, 25))
rows = []
for _, row in keywords.iterrows():
    kw, geo = str(row["keyword"]), str(row["geo"])
    try:
        pytrends.build_payload([kw], timeframe="today 3-m", geo=geo)
        frame = pytrends.interest_over_time()
        if not frame.empty and kw in frame:
            for day, value in frame[kw].items():
                rows.append({"keyword": kw, "geo": geo, "date": str(day.date()),
                             "interest_0_100": int(value), "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
                             "source": "Google Trends normalized interest (unofficial pytrends client)"})
        time.sleep(3)
    except Exception as exc:
        print(f"Skipped {kw}: {exc}")
if rows:
    new = pd.DataFrame(rows)
    if out.exists():
        old = pd.read_csv(out)
        new = pd.concat([old, new], ignore_index=True).drop_duplicates(["keyword","geo","date"], keep="last")
    new.to_csv(out, index=False)
    print(f"Saved {len(rows)} trend rows")
else:
    print("No trend data returned; leaving existing snapshot unchanged.")
