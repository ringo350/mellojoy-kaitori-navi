"""JAN版タブの F:M（店舗の価格）と 2行目（日付）を、シート1とルデヤのサイトから作り直す。

使い方:  python jan_sync.py
  出力:  jan_paste.tsv   … JAN版の F4 に貼る（8列 × 商品行）。空欄は「今のまま」ではなく空文字になるので、
                           そのまま貼るために、更新しない行は今のJAN版の値をそのまま入れてある。
         jan_dates.tsv   … JAN版の F2 に貼る（8列の2行目）
  貼り付けは Chrome で JAN版（gid=1867663854）の F4 / F2 に ctrl+v（SKILL.md の 3.7 章）。

対応のしかた:
  - JANが入っている行は、MAPPING の「シート1の型番（または商品名の一部）」でシート1の行を探し、その行の F:M を写す。
  - 買取ルデヤの列（G）は、ルデヤのサイトにあるJAN別の「買取価格」を優先する（サイズ違い・味違いまで正確）。
  - MAPPING にない行・対応が見つからない行は、今のJAN版の値を変えない。
  - JANが空の行（59行目以降）は、A列の商品名がシート1と同じ行から写す。
"""
import csv, io, re, sys, urllib.request
from pathlib import Path

SHEET = "1CWqJoOFBBLYPYfJ5ZjumIgQIGQ-NLSj1Qu2crMpQJ6k"
JAN_GID, MAIN_GID = 1867663854, 0
HERE = Path(__file__).parent
F, M = 5, 12                         # 店舗列 F〜M（0始まり）
G = 6                                # 買取ルデヤの列

MAPPING = {   # JAN -> シート1で探す文字列（型番か商品名の一部）
    "4570266740133": "A026", "4570266740195": "A032", "4570266740706": "A037",
    "4570266740454": "Z072-10", "4570266740256": "A036", "4570266740171": "A030",
    "4570266741253": "A041", "4570266740492": "Z072-14", "4570266740232": "A035",
    "4570266740577": "A039", "4570266740478": "Z072-9", "4570266740058": "Z001-4",
    "4570266740638": "Z078-2", "4570266740270": "A038", "4570266741000": "Z079-4",
    "4570266740157": "A028", "4570266740218": "A034", "4570266740591": "A040",
    "4570266740379": "Z048-8", "4570266740393": "Z048-10", "4570266741321": "Z076-2",
    "4570266741062": "Z080-1", "4570266741642": "Z080-1",
    "4570266741505": "プリンケーキ", "4570266741604": "ゴーストクリームパピー",
    "4570266741581": "ミイラモーモーピギー", "4570266741628": "パンプキンボビー",
    "4570266740782": "Z074", "4570266740843": "Z074",
    "4570266740416": "Z072-5", "4570266740430": "Z072-8", "4570266740515": "Z072-7",
    "4570266741277": "スウォールマウス", "4570266741772": "チョコレコード",
    "4570266740614": "Z002-1", "4570266741888": "Z002-1",
    "4570266741710": "モメンドウフ", "4570266741796": "メロジョイの日",
    "4570266741826": "Z094", "4570266741864": "Z095-1", "4570266741840": "Z095-2",
    "4570266740720": "Z060-1", "4570266741758": "ドーパミン王国シリーズ（第2弾）",
}


def get_csv(gid):
    u = f"https://docs.google.com/spreadsheets/d/{SHEET}/export?format=csv&gid={gid}"
    with urllib.request.urlopen(u, timeout=60) as r:
        return list(csv.reader(io.StringIO(r.read().decode("utf-8"))))


def rudeya_prices():
    req = urllib.request.Request("https://kaitori-rudeya.com/category/detail/258",
                                 headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    out = {}
    for art in re.split(r'<article class="pgrid-card"', html)[1:]:
        j = re.search(r"JAN:\s*(\d{13})", art)
        p = re.search(r'product-card-price-value">([\d,]+)', art)
        if j and p and j.group(1) not in out:
            out[j.group(1)] = p.group(1)
    return out


def find_main_row(main, key):
    """シート1の商品行を、型番（【】内）か商品名の一部で探す。見つからなければ None。"""
    code = re.fullmatch(r"[A-Z]\d+(-\d+)?", key) is not None
    hits = []
    for r in main[3:]:
        a = r[0] if r else ""
        if not a.strip():
            continue
        if code:
            if re.search(r"【" + re.escape(key) + r"】", a):
                hits.append(r)
        elif key in a:
            hits.append(r)
    return hits[0] if hits else None


def cell(r, c):
    return r[c] if c < len(r) else ""


def main():
    main_rows, jan_rows = get_csv(MAIN_GID), get_csv(JAN_GID)
    rud = rudeya_prices()
    names1 = {r[0].strip(): r for r in main_rows[3:] if r and r[0].strip()}

    paste, changed, unmapped = [], 0, []
    for r in jan_rows[3:]:
        if not r or not r[0].strip():
            continue
        cur = [cell(r, c) for c in range(F, M + 1)]
        jan = cell(r, 1).strip()
        src = None
        if jan:
            key = MAPPING.get(jan)
            src = find_main_row(main_rows, key) if key else None
            if key and not src:
                unmapped.append(f"{r[0]} ({key})")
        else:
            src = names1.get(r[0].strip())
        new = list(cur)
        if src:
            for k, c in enumerate(range(F, M + 1)):
                new[k] = cell(src, c)
        if jan and jan in rud:
            new[G - F] = rud[jan]
        if new != cur:
            changed += 1
        paste.append(new)

    dates = [cell(main_rows[1], c) for c in range(F, M + 1)]
    tsv = lambda rows: "\n".join("\t".join(x.replace(",", "") for x in row) for row in rows)
    (HERE / "jan_paste.tsv").write_text(tsv(paste), encoding="utf-8")
    quoted = ["\"" + d.replace("\"", "\"\"") + "\"" if "\n" in d else d for d in dates]
    (HERE / "jan_dates.tsv").write_text("\t".join(quoted), encoding="utf-8")
    print(f"JAN版の商品行={len(paste)}  値が変わる行={changed}  ルデヤのJAN価格={len(rud)}件")
    if unmapped:
        print("シート1に見つからない対応:", "; ".join(unmapped))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
