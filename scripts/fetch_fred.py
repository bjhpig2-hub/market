"""FRED(미국 세인트루이스 연준) 공개 CSV에서 경제 지표를 받아 data/macro.json으로 저장.
API 키가 필요 없는 fredgraph.csv 엔드포인트를 사용합니다. GitHub Actions에서 매일 실행됩니다.
실행: python scripts/fetch_fred.py
"""
import csv, io, json, datetime, urllib.request, pathlib, sys

# key: (FRED 시리즈 ID, 변환, 그래프에 남길 개수)
# 변환: level = 값 그대로, yoy = 12개월 전 대비 상승률(%)
SERIES = {
    "fed":    ("DFEDTARU", "level", 120),   # 미국 기준금리(목표 상단), %
    "us10y":  ("DGS10", "level", 120),      # 미 국채 10년물 금리, %
    "us2y":   ("DGS2", "level", 120),       # 미 국채 2년물 금리, %
    "cpi":    ("CPIAUCSL", "yoy", 36),      # 소비자물가지수 전년 대비, %
    "core":   ("CPILFESL", "yoy", 36),      # 근원 CPI 전년 대비, %
    "pce":    ("PCEPILFE", "yoy", 36),      # 근원 PCE 물가 전년 대비, %
    "unrate": ("UNRATE", "level", 36),      # 실업률, %
    "gdp":    ("A191RL1Q225SBEA", "level", 16),  # 실질 GDP 성장률(전기 대비 연율), %
    "krw":    ("DEXKOUS", "level", 120),    # 원/달러
    "jpy":    ("DEXJPUS", "level", 120),    # 엔/달러
    "eur":    ("DEXUSEU", "level", 120),    # 달러/유로
    "cny":    ("DEXCHUS", "level", 120),    # 위안/달러
    "inr":    ("DEXINUS", "level", 120),    # 루피/달러
    "gbp":    ("DEXUSUK", "level", 120),    # 달러/파운드
    "cad":    ("DEXCAUS", "level", 120),    # 캐나다달러/달러
    "brl":    ("DEXBZUS", "level", 120),    # 헤알/달러
    "mxn":    ("DEXMXUS", "level", 120),    # 페소/달러
    "twd":    ("DEXTAUS", "level", 120),    # 대만달러/달러
    "dxy":    ("DTWEXBGS", "level", 120),   # 달러 지수(광의, 무역가중)
    "vix":    ("VIXCLS", "level", 120),     # VIX 변동성 지수
    "wti":    ("DCOILWTICO", "level", 120), # WTI 유가, 달러/배럴
    "sp500":  ("SP500", "level", 120),
    "nasdaq": ("NASDAQCOM", "level", 120),
    "nikkei": ("NIKKEI225", "level", 120),
    "ecb":    ("ECBDFR", "level", 120),     # ECB 예금금리, %
}

def fetch(sid, start):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}"
    req = urllib.request.Request(url, headers={"User-Agent": "bomnalnote-market/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        text = r.read().decode("utf-8")
    rows = []
    for row in csv.reader(io.StringIO(text)):
        if len(row) < 2 or row[0].lower().startswith(("date", "observation")):
            continue
        try:
            rows.append((row[0], float(row[1])))
        except ValueError:
            continue  # FRED는 빈 값을 "."로 표시
    return rows

def main():
    start = (datetime.date.today() - datetime.timedelta(days=365 * 4)).isoformat()
    out_path = pathlib.Path(__file__).resolve().parent.parent / "data" / "macro.json"
    old = {}
    if out_path.exists():
        try:
            old = json.loads(out_path.read_text(encoding="utf-8")).get("series", {})
        except Exception:
            old = {}
    series, failed = {}, []
    for key, (sid, mode, keep) in SERIES.items():
        try:
            rows = fetch(sid, start)
            if mode == "yoy":
                rows = [(rows[i][0], round((rows[i][1] / rows[i - 12][1] - 1) * 100, 2)) for i in range(12, len(rows))]
            if len(rows) < 2:
                raise ValueError("데이터 부족")
            hist = rows[-keep:]
            series[key] = {"id": sid, "mode": mode, "date": hist[-1][0], "value": hist[-1][1],
                           "prevDate": hist[-2][0], "prev": hist[-2][1], "hist": hist}
        except Exception as e:  # 한 지표가 실패해도 나머지는 갱신하고, 실패한 것은 이전 값을 유지
            failed.append(f"{key}({sid}): {e}")
            if key in old:
                series[key] = old[key]
    if not series:
        print("모든 지표를 받지 못했습니다:", failed); sys.exit(1)
    data = {"updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "source": "FRED, Federal Reserve Bank of St. Louis", "series": series, "failed": failed}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"저장: {len(series)}개 지표, 실패 {len(failed)}개", failed)

if __name__ == "__main__":
    main()
