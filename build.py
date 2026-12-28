"""シートの内容から index.html（メロジョイ買取ナビ）を作る。

使い方:  python build.py
  - 公開シート(シート1)のCSVを読み、template.html の /*DATA*/ に埋め込んで index.html に書き出す。
  - 毎日の自動更新のあとに実行し、できた index.html を公開し直す。
"""
import csv, io, json, re, sys, urllib.request
from pathlib import Path

SHEET = "1CWqJoOFBBLYPYfJ5ZjumIgQIGQ-NLSj1Qu2crMpQJ6k"
GID = 0
HERE = Path(__file__).parent

FIRST_SHOP, LAST_SHOP = 5, 12          # F〜M（0始まり）
MERCARI = 29                           # AD
SHIP_NOTES = {
    "PAINT HOUSE": "LINEのグループで直接やりとり。着払いで送れる。到着後、検品して即日〜翌日に振込。",
    "森森買取": "着払いは条件あり。申込の画面で確認してください。",
    "買取ルデヤ": "承認メールが来た時の値段で決まります。送料は自分持ちの場合があるので、申込の画面で確認してください。",
}


def num(s):
    s = (s or "").replace(",", "").replace("円", "").strip()
    return int(s) if re.fullmatch(r"-?\d+", s) else None


def fetch_csv():
    url = f"https://docs.google.com/spreadsheets/d/{SHEET}/export?format=csv&gid={GID}"
    with urllib.request.urlopen(url, timeout=60) as r:
        return list(csv.reader(io.StringIO(r.read().decode("utf-8"))))


def main():
    rows = fetch_csv()
    urls, dates, head = rows[0], rows[1], rows[2]

    shops = []
    for c in range(FIRST_SHOP, LAST_SHOP + 1):
        name_full = head[c].replace("\n", " ").strip()
        if not name_full:
            continue
        short = re.sub(r"（.*?）", "", head[c]).split("\n")[0].strip()
        d = (dates[c] if c < len(dates) else "").split("\n")
        upd = d[0].replace("価格表", "").replace("更新", "").strip() if d else ""
        shops.append({
            "id": f"s{c}", "col": c, "n": short, "full": name_full,
            "url": urls[c].strip() if c < len(urls) else "",
            "d": upd, "c": (d[1].replace("集計", "").strip() if len(d) > 1 else ""),
            "ship": SHIP_NOTES.get(short, ""),
        })

    items = []
    for r in rows[3:]:
        if not r or not r[0].strip():
            continue
        name = r[0].split(" - ")[-1].strip()   # 「シリーズ名 - 商品名【型番】」は、商品名のほうを使う
        p = {}
        for s in shops:
            v = num(r[s["col"]]) if s["col"] < len(r) else None
            if v:
                p[s["id"]] = v
        it = {"name": name, "t": num(r[2]) or None, "p": p}
        m = num(r[MERCARI]) if MERCARI < len(r) else None
        if m:
            it["m"] = m
        if r[1].strip().startswith("http"):
            it["u"] = r[1].strip()
        if p or m:
            items.append(it)

    mer_head = (head[MERCARI] if MERCARI < len(head) else "").replace("\n", " ")
    mer_date = (dates[MERCARI] if MERCARI < len(dates) else "").replace("\n", " ")
    data = {"shops": shops, "items": items, "mer": mer_date, "built": ""}
    import datetime
    data["built"] = datetime.datetime.now().strftime("%m/%d %H:%M")

    html = (HERE / "template.html").read_text(encoding="utf-8")
    html = html.replace("/*DATA*/", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    (HERE / "index.html").write_text(html, encoding="utf-8")
    print(f"shops={len(shops)} items={len(items)} bytes={len(html)}  mercari-head={mer_head!r}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
