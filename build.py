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


def fetch_csv(gid=GID):
    url = f"https://docs.google.com/spreadsheets/d/{SHEET}/export?format=csv&gid={gid}"
    with urllib.request.urlopen(url, timeout=60) as r:
        return list(csv.reader(io.StringIO(r.read().decode("utf-8"))))


def clean_name(s):
    """表示用の短い名前にする（【型番】・先頭の「メロジョイ」・「ブラインドBOX」を外す）。"""
    s = re.sub(r"【[^】]*】", "", s)
    s = re.sub(r"^\s*メロ(ー)?ジョイ\s*", "", s)
    s = s.replace("ブラインドBOX", "").replace("  ", " ")
    return s.strip(" -　")


def rudeya_thumbs():
    """買取ルデヤの価格ページにある商品写真（JAN → 画像URL）。"""
    req = urllib.request.Request("https://kaitori-rudeya.com/category/detail/258",
                                 headers={"User-Agent": "Mozilla/5.0"})
    try:
        html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    except Exception:
        return {}
    out = {}
    for art in re.split(r'<article class="pgrid-card"', html)[1:]:
        j = re.search(r"JAN:\s*(\d{13})", art)
        im = re.search(r'<img src="(https://[^"]+)"', art)
        if j and im and j.group(1) not in out:
            out[j.group(1)] = im.group(1)
    return out


def main():
    rows = fetch_csv()
    sys.path.insert(0, str(HERE))
    from jan_sync import MAPPING, find_main_row
    thumbs = rudeya_thumbs()
    jan_rows = fetch_csv(1867663854)
    jan_name = {r[1].strip(): r[0] for r in jan_rows[3:] if len(r) > 1 and r[1].strip()}
    img_by_name, short_by_name = {}, {}
    for jan, key in MAPPING.items():
        r = find_main_row(rows, key)
        if not r or r[0] in short_by_name:
            continue
        if jan in thumbs:
            img_by_name[r[0]] = thumbs[jan]
        if jan in jan_name:
            short_by_name[r[0]] = jan_name[jan]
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
        name = clean_name(short_by_name.get(r[0]) or r[0].split(" - ")[-1])
        p = {}
        for s in shops:
            v = num(r[s["col"]]) if s["col"] < len(r) else None
            if v:
                p[s["id"]] = v
        it = {"name": name, "t": num(r[2]) or None, "p": p}
        if r[0] in img_by_name:
            it["img"] = img_by_name[r[0]]
        m = num(r[MERCARI]) if MERCARI < len(r) else None
        if m:
            it["m"] = m
        if r[1].strip().startswith("http"):
            it["u"] = r[1].strip()
        if p or m:
            items.append(it)

    # シート1にない商品（JAN版にだけある）も入れる。例: 贅沢スフレ プレーン Lサイズ
    seen = {it["name"] for it in items}
    for r in jan_rows[3:]:
        if len(r) < 2 or not r[1].strip() or r[1].strip() in MAPPING:
            continue
        p = {}
        for s in shops:
            v = num(r[s["col"]]) if s["col"] < len(r) else None
            if v:
                p[s["id"]] = v
        nm = clean_name(r[0])
        if p and nm and nm not in seen:
            it = {"name": nm, "t": num(r[2]) or None, "p": p}
            if r[1].strip() in thumbs:
                it["img"] = thumbs[r[1].strip()]
            items.append(it)
            seen.add(nm)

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
