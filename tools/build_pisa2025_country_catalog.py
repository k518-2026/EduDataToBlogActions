"""PISA 2025 の国・地域別の平均得点に、国の特徴を 1 つ結びつけたカタログ JSON を、公表元の原本から作る。

    python -m tools.build_pisa2025_country_catalog

特徴は 3 つ（それぞれ別のカタログにする）
  gdp      … 一人当たり GDP（購買力平価、2021年基準の国際ドル、2024年）　世界銀行
  escs     … 生徒の社会・経済・文化的背景の指標 ESCS の国の平均　OECD PISA 2025 Table I.B1.2b.1
  history  … 国家の歴史の長さ（最初に国家があった50年の区切りの始まりから2000年まで）　Borcan・Olsson・Putterman

手で入力した数値は 1 つもない。国の名前の対応だけは表に書き、相手の表の国名と合うことを確かめる。
"""
import json
from pathlib import Path

from tools.build_pisa2025_gender_catalog import JA, SAMPLING_NOTE, _num
from tools.xlsx_read import read_xlsx

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "source"
OUT = ROOT / "verified_paper" / "data"

SCORE_FILE = SRC / "pisa2025_vol1_table_B1.2a_mrq53f.xlsx"
ESCS_FILE = SRC / "pisa2025_escs" / "pisa2025_vol1_table_B1.2b_k68msa.xlsx"
GDP_FILE = SRC / "worldbank" / "gdp_pcap_ppp_2024.json"
HISTORY_FILE = SRC / "statehist" / "BOP Extended State History Data.xlsx"
SCORE_TABLES = {"数学": "Table I.B1.2a.38", "読解力": "Table I.B1.2a.37", "科学": "Table I.B1.2a.36"}
CHECKED_ON = "2026-12-28"

# 国の一部の地域。国全体の値をあてると別の集団の値になるので、GDP と国の歴史では使わない。
PARTIAL = {"B-S-J-Z (China)", "Dushanbe (Tajikistan)", "Kurdistan Region (Iraq)", "Ukrainian regions (17 of 27)"}

# PISA の国名 → 世界銀行の国名（違うものだけ）
WB_NAME = {
    "Albania*": "Albania", "Canada*": "Canada", "Netherlands*": "Netherlands", "New Zealand*": "New Zealand",
    "Norway*": "Norway", "United States*": "United States", "Hong Kong (China)": "Hong Kong SAR, China",
    "Korea": "Korea, Rep.", "Kyrgyzstan": "Kyrgyz Republic", "Macao (China)": "Macao SAR, China",
    "Palestinian Authority": "West Bank and Gaza", "Türkiye": "Turkiye",
}
# PISA の国名 → 国の歴史の表の国名（違うものだけ）
HISTORY_NAME = {
    "Albania*": "Albania", "Canada*": "Canada", "Netherlands*": "Netherlands", "New Zealand*": "New Zealand",
    "Norway*": "Norway", "United States*": "United States", "Hong Kong (China)": "Hong Kong, China",
    "Korea": "Korea, Rep.", "Brunei Darussalam": "Brunei", "Czechia": "Czech Republic",
    "Chinese Taipei": "Taiwan, China", "North Macedonia": "Macedonia", "Slovak Republic": "Slovakia",
    "Türkiye": "Turkey", "Viet Nam": "Vietnam",
}
# 国の歴史の表が、今の国と違うまとまりで作られているもの
HISTORY_OTHER_UNIT = {"Serbia": "Serbia and Montenegro"}


def scores() -> dict:
    """PISA の国名 → {教科: 平均得点（表になければ None）}。"""
    sheets = read_xlsx(SCORE_FILE)
    out = {en: {} for en in JA}
    for subject, name in SCORE_TABLES.items():
        table = sheets[name]
        head = next(r for r in table if r and "PISA 2025" in r)
        col = head.index("PISA 2025")
        rows = {r[0]: r for r in table if r and isinstance(r[0], str)}
        for en in JA:
            value = _num(rows[en][col]) if en in rows and col < len(rows[en]) else None
            out[en][subject] = None if value is None else round(value, 1)
    assert out["Japan"]["数学"] == 525.4, out["Japan"]
    return out


def escs() -> tuple:
    rows = {r[0]: r for r in read_xlsx(ESCS_FILE)["Table I.B1.2b.1"] if r and isinstance(r[0], str)}
    out, skipped = {}, {}
    for en in JA:
        value = _num(rows[en][1]) if en in rows else None
        if value is None:
            skipped[en] = "ESCSの値がない"
        else:
            out[en] = {"指標値": round(value, 3)}
    return out, skipped


def gdp() -> tuple:
    records = json.loads(GDP_FILE.read_text(encoding="utf-8"))[1]
    by_name = {r["country"]["value"]: r for r in records}
    out, skipped = {}, {}
    for en in JA:
        if en in PARTIAL:
            skipped[en] = "国の一部の地域"
            continue
        record = by_name.get(WB_NAME.get(en, en))
        if record is None or record["value"] is None:
            skipped[en] = "世界銀行の値がない"
            continue
        assert record["date"] == "2024" and record["indicator"]["id"] == "NY.GDP.PCAP.PP.KD", record
        out[en] = {"指標値": round(record["value"])}
    return out, skipped


def history() -> tuple:
    rows = read_xlsx(HISTORY_FILE)["statehist summary"]
    periods, names = rows[0], rows[1]
    index_col = names.index("statehiste01n")
    # 2列目から110列が、新しい順の50年ごとの区切り（紀元後が40個、そのあと紀元前が70個）
    assert (periods[2], periods[41].strip(), periods[42], periods[111]) == ("1951-2000", "1-50", "1-50", "3451-3500"), periods[:3]
    by_name = {r[1]: r for r in rows[2:] if r and isinstance(r[0], str) and len(r[0]) == 3}
    out, skipped = {}, {}
    for en in JA:
        if en in PARTIAL:
            skipped[en] = "国の一部の地域"
            continue
        if en in HISTORY_OTHER_UNIT:
            skipped[en] = "表では今と違う国のまとまり"
            continue
        row = by_name.get(HISTORY_NAME.get(en, en))
        if row is None:
            skipped[en] = "表にない"
            continue
        positive = [k for k in range(110) if _num(row[2 + k]) and row[2 + k] > 0]
        if not positive:
            skipped[en] = "国家の記録がない"
            continue
        out[en] = {"指標値": 50 * (max(positive) + 1), "国家の歴史の指数": round(float(row[index_col]), 4)}
    assert out["Japan"]["指標値"] == 1750, out["Japan"]
    return out, skipped


def _escs_table(name: str) -> dict:
    return {r[0]: r for r in read_xlsx(ESCS_FILE)[name] if r and isinstance(r[0], str)}


def escs_link() -> tuple:
    """得点のばらつきのうち ESCS で説明される割合（%）。教科ごとに値が違う。"""
    tables = {"数学": "Table I.B1.2b.27", "読解力": "Table I.B1.2b.26", "科学": "Table I.B1.2b.25"}
    out, skipped = {en: {} for en in JA}, {}
    for subject, name in tables.items():
        sheet = read_xlsx(ESCS_FILE)[name]
        head = next(r for r in sheet if r and "PISA 2025" in r)
        col = head.index("PISA 2025")
        rows = _escs_table(name)
        for en in JA:
            value = _num(rows[en][col]) if en in rows and col < len(rows[en]) else None
            out[en][f"指標値_{subject}"] = None if value is None else round(value, 2)
    for en in list(out):
        if all(v is None for v in out[en].values()):
            skipped[en] = "割合の値がない"
            del out[en]
    assert out["Japan"]["指標値_数学"] == 8.35, out["Japan"]
    return out, skipped


def _variation(col: int, heading: str, digits: int, japan: float) -> tuple:
    """Table I.B1.2b.18（全学年の生徒）の1列。"""
    sheet = read_xlsx(ESCS_FILE)["Table I.B1.2b.18"]
    head = next(r for r in sheet if r and any(isinstance(c, str) and c.startswith("Mean ESCS") for c in r))
    assert head[col].startswith(heading), head
    rows = _escs_table("Table I.B1.2b.18")
    out, skipped = {}, {}
    for en in JA:
        value = _num(rows[en][col]) if en in rows and col < len(rows[en]) else None
        if value is None:
            skipped[en] = "値がない"
        else:
            out[en] = {"指標値": round(value, digits)}
    assert out["Japan"]["指標値"] == japan, out["Japan"]
    return out, skipped


def inclusion() -> tuple:
    return _variation(13, "Index of social inclusion", 2, 77.99)


def escs_variation() -> tuple:
    return _variation(4, "Total variation in ESCS", 3, 0.508)


FACTORS = {
    "pisa2025_by_escslink": {
        "factor": "escslink", "reader": escs_link, "name": "家庭背景と得点の結びつきの強さ", "unit": "%", "log": False,
        "title": "PISA 2025の平均得点と、家庭背景と得点の結びつきの強さ",
        "source_name": "OECD PISA 2025 Results (Volume I)",
        "note": "指標は、得点のばらつきのうちESCSで説明される割合（Table I.B1.2b.25、26、27）。値が大きいほど家庭背景と得点の結びつきが強い。",
    },
    "pisa2025_by_inclusion": {
        "factor": "inclusion", "reader": inclusion, "name": "社会的な混ざり具合の指数", "unit": "指数", "log": False,
        "title": "PISA 2025の平均得点と学校の社会的な混ざり具合",
        "source_name": "OECD PISA 2025 Results (Volume I)",
        "note": "指標は Table I.B1.2b.18 の social inclusion の指数。ESCSのばらつきのうち学校の中にある割合で、大きいほど家庭背景の違う生徒が同じ学校にいる。",
    },
    "pisa2025_by_escsvar": {
        "factor": "escsvar", "reader": escs_variation, "name": "家庭背景のばらつき", "unit": "分散", "log": False,
        "title": "PISA 2025の平均得点と家庭背景のばらつき",
        "source_name": "OECD PISA 2025 Results (Volume I)",
        "note": "指標は Table I.B1.2b.18 のESCSの全体の分散。大きいほど国の中の家庭背景の違いが大きい。",
    },
    "pisa2025_by_gdp": {
        "factor": "gdp", "reader": gdp, "name": "一人当たりGDP", "unit": "国際ドル", "log": True,
        "title": "PISA 2025の平均得点と一人当たりGDP",
        "source_name": "OECD PISA 2025 Results (Volume I)、世界銀行 World Development Indicators",
        "note": "一人当たりGDPは、世界銀行の NY.GDP.PCAP.PP.KD（購買力平価、2021年基準の国際ドル）の2024年の値。",
    },
    "pisa2025_by_escs": {
        "factor": "escs", "reader": escs, "name": "家庭の社会・経済・文化的背景（ESCS）の平均", "unit": "指標", "log": False,
        "title": "PISA 2025の平均得点と家庭の社会・経済・文化的背景",
        "source_name": "OECD PISA 2025 Results (Volume I)",
        "note": "ESCSは Table I.B1.2b.1 の国の平均。親の職業、親の学歴、家庭の持ち物をまとめた指標で、親の所得そのものではない。",
    },
    "pisa2025_by_statehistory": {
        "factor": "history", "reader": history, "name": "国家の歴史の長さ", "unit": "年", "log": False,
        "title": "PISA 2025の平均得点と国家の歴史の長さ",
        "source_name": "OECD PISA 2025 Results (Volume I)、Extended State History Index (Borcan, Olsson, Putterman)",
        "note": ("国家の歴史の長さは、部族を超える政府が現在の国の領域にあった最初の50年の区切りの始まりから2000年まで。"
                 "途中の中断や外国による支配は考えていない。指数（statehiste01n）はそれらを重みづけした公表値。"),
    },
}


def build(dataset_id: str) -> dict:
    spec = FACTORS[dataset_id]
    values, skipped = spec["reader"]()
    table = scores()
    rows = []
    for en, extra in values.items():
        score = table[en]
        if all(v is None for v in score.values()):
            skipped[en] = "得点がない"
            continue
        rows.append({"国・地域": JA[en], **{f"{s}得点": v for s, v in score.items()}, **extra})
    rows.sort(key=lambda r: r["国・地域"])
    excluded = [f"{JA[en]}（{why}）" for en, why in skipped.items()]
    return {
        "id": dataset_id, "factor": spec["factor"], "factor_name": spec["name"], "factor_unit": spec["unit"],
        "log": spec["log"], "title": spec["title"], "source_name": spec["source_name"],
        "verification": {"status": "verified", "checked_on": CHECKED_ON, "note": (
            "公表元の原本から tools/build_pisa2025_country_catalog.py で機械的に作成。手入力の数値はない。" + spec["note"]
            + "標本抽出基準の注意（*）がOECDの表にある国（" + "・".join(JA[k] for k in sorted(SAMPLING_NOTE)) + "）も含めている。")},
        "excluded": excluded,
        "data": rows,
    }


def main():
    OUT.mkdir(exist_ok=True)
    for dataset_id in FACTORS:
        doc = build(dataset_id)
        path = OUT / f"{dataset_id}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print("wrote", path.name, len(doc["data"]), "rows / excluded:", "、".join(doc["excluded"]))
        for s in ("数学", "読解力", "科学"):
            print("   ", s, sum(r[f"{s}得点"] is not None for r in doc["data"]))


if __name__ == "__main__":
    main()
