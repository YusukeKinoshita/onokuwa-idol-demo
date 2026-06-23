#!/usr/bin/env python3
"""
FOURTEEN THE GAMES 2026 (小玉ゴルフ倶楽部・ダブルス) コンペ集計やり直し。

新ペリア方式:
  隠しホール12: 1,2,3,4,7,9,12,13,14,15,16,18
  H    = 隠し12ホールの合計打数
  HDCP = (H * 1.5 - 72) * 0.8      (上限キャップなし)
  GROSS= 18ホールの合計打数
  NET  = GROSS - HDCP
  順位 = NET 昇順 (同点は HDCP の小さい方=グロス上位を上位とする)

scores_raw.csv を読み込み、HDCP / NET / 順位 を独立に再計算して
results.csv を出力。印刷値 (hdcp_printed / net_printed / rank_printed) が
あれば差異を検出してレポートする。
"""
import csv
import os
import sys

HIDDEN = [1, 2, 3, 4, 7, 9, 12, 13, 14, 15, 16, 18]
HOLES = list(range(1, 19))
HERE = os.path.dirname(os.path.abspath(__file__))


def compute_hdcp(holes):
    """holes: dict {1..18: strokes} -> 新ペリアHDCP (float, 小数1位)"""
    H = sum(holes[i] for i in HIDDEN)
    hdcp = (H * 1.5 - 72) * 0.8
    return round(hdcp, 1)


def f(x):
    """数値を空欄許容でパース。空なら None。"""
    x = (x or "").strip()
    if x == "":
        return None
    return float(x) if ("." in x) else int(x)


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def process(rows):
    out = []
    for r in rows:
        holes = {i: f(r.get(f"h{i}")) for i in HOLES}
        missing = [i for i in HOLES if holes[i] is None]
        rec = {
            "team": r.get("team", "").strip(),
            "player1": r.get("player1", "").strip(),
            "player2": r.get("player2", "").strip(),
            "rank_printed": r.get("rank_printed", "").strip(),
            "hdcp_printed": f(r.get("hdcp_printed")),
            "net_printed": f(r.get("net_printed")),
            "gross_printed": f(r.get("gross_printed")),
            "out_printed": f(r.get("out")),
            "in_printed": f(r.get("in")),
            "holes": holes,
            "missing": missing,
        }
        if not missing:
            gross = sum(holes[i] for i in HOLES)
            hdcp = compute_hdcp(holes)
            rec["gross"] = gross
            rec["hdcp"] = hdcp
            rec["net"] = round(gross - hdcp, 1)
            rec["out_calc"] = sum(holes[i] for i in range(1, 10))
            rec["in_calc"] = sum(holes[i] for i in range(10, 19))
        out.append(rec)
    return out


def rank(records):
    done = [r for r in records if "net" in r]
    done.sort(key=lambda r: (r["net"], r["hdcp"]))
    last_net = last_hdcp = None
    rk = 0
    for i, r in enumerate(done, 1):
        if (r["net"], r["hdcp"]) != (last_net, last_hdcp):
            rk = i
            last_net, last_hdcp = r["net"], r["hdcp"]
        r["rank"] = rk
    return done


def validate(records):
    issues = []
    for r in records:
        if r["missing"]:
            issues.append(f"[データ欠落] {r['team']}: 未入力ホール {r['missing']}")
            continue
        if r["out_printed"] is not None and r["out_printed"] != r["out_calc"]:
            issues.append(f"[OUT不一致] {r['team']}: 印刷={r['out_printed']} 計算={r['out_calc']}")
        if r["in_printed"] is not None and r["in_printed"] != r["in_calc"]:
            issues.append(f"[IN不一致] {r['team']}: 印刷={r['in_printed']} 計算={r['in_calc']}")
        if r["gross_printed"] is not None and r["gross_printed"] != r["gross"]:
            issues.append(f"[GROSS不一致] {r['team']}: 印刷={r['gross_printed']} 計算={r['gross']}")
    return issues


def diff_report(records):
    diffs = []
    for r in records:
        if "hdcp" not in r:
            continue
        if r["hdcp_printed"] is not None and abs(r["hdcp_printed"] - r["hdcp"]) > 1e-9:
            diffs.append(f"[HDCP誤り] {r['team']}: 印刷={r['hdcp_printed']} → 正={r['hdcp']}")
        if r["net_printed"] is not None and abs(r["net_printed"] - r["net"]) > 1e-9:
            diffs.append(f"[NET誤り]  {r['team']}: 印刷={r['net_printed']} → 正={r['net']}")
        if r["rank_printed"] and r["rank_printed"].isdigit() and int(r["rank_printed"]) != r["rank"]:
            diffs.append(f"[順位変動] {r['team']}: 印刷={r['rank_printed']} → 正={r['rank']}")
    return diffs


def write_results(records, path):
    cols = ["rank", "team", "player1", "player2", "gross",
            "hdcp", "net", "rank_printed", "hdcp_printed", "net_printed"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in sorted(records, key=lambda x: x.get("rank", 9999)):
            w.writerow([r.get(c, "") for c in cols])


def selftest():
    # 検算用ワーク例: 全18ホール一律6打 -> GROSS=108
    holes = {i: 6 for i in HOLES}
    H = sum(holes[i] for i in HIDDEN)            # 12*6 = 72
    assert H == 72
    hdcp = compute_hdcp(holes)                   # (72*1.5-72)*0.8 = (108-72)*0.8 = 28.8
    assert abs(hdcp - 28.8) < 1e-9, hdcp
    net = 108 - hdcp                             # 79.2
    assert abs(net - 79.2) < 1e-9, net
    print("selftest OK: H=72 -> HDCP=28.8, NET=79.2")


def main():
    selftest()
    raw = os.path.join(HERE, "scores_raw.csv")
    if not os.path.exists(raw):
        print(f"\n(まだ {raw} がありません。写真から確定したデータを入れてから再実行してください)")
        return
    records = process(load_rows(raw))
    ranked = rank(records)
    issues = validate(records)
    diffs = diff_report(records)

    print("\n=== 整合チェック (OCR/元集計の取りこぼし) ===")
    print("\n".join(issues) if issues else "問題なし")
    print("\n=== 印刷値との差異 (=集計ミス) ===")
    print("\n".join(diffs) if diffs else "差異なし")

    write_results(records, os.path.join(HERE, "results.csv"))
    print("\n=== 修正後 順位表 ===")
    print(f"{'順位':>3} {'チーム':<16} {'GROSS':>5} {'HDCP':>5} {'NET':>6}")
    for r in ranked:
        print(f"{r['rank']:>3} {r['team']:<16} {r['gross']:>5} {r['hdcp']:>5} {r['net']:>6}")


if __name__ == "__main__":
    main()
