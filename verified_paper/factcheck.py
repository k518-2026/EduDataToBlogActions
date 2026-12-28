"""本文の数値を、論文づくりのコードを使わずに原本から読み直して照合する。

    python -m verified_paper.factcheck          全部の論文を調べ、結果を verification.json に書く

別の読み取り（openpyxl）と Python 標準の統計で、群の平均、F、η²、r、国の数、見込みより高い・低い国と日本の値を作り、
本文に同じ値があるかを見る。JASP に付属の R があれば、3群の比較のベイズファクターも BayesFactor::anovaBF で照合する。
"""
import ast
import csv
import json
import math
import statistics as st
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import openpyxl

from verified_paper import compose, gate

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = ROOT / "data" / "source"
OUT = HERE / "verification.json"
SUBJECTS = ("数学", "読解力", "科学")
JASP = Path("C:/Program Files/JASP")

SCORE_FILE = SRC / "pisa2025_vol1_table_B1.2a_mrq53f.xlsx"
ESCS_FILE = SRC / "pisa2025_escs" / "pisa2025_vol1_table_B1.2b_k68msa.xlsx"
WB_NAMES = {"Albania*": "Albania", "Canada*": "Canada", "Netherlands*": "Netherlands", "New Zealand*": "New Zealand",
            "Norway*": "Norway", "United States*": "United States", "Hong Kong (China)": "Hong Kong SAR, China",
            "Korea": "Korea, Rep.", "Kyrgyzstan": "Kyrgyz Republic", "Macao (China)": "Macao SAR, China",
            "Palestinian Authority": "West Bank and Gaza", "Türkiye": "Turkiye"}
PARTIAL = {"B-S-J-Z (China)", "Dushanbe (Tajikistan)", "Kurdistan Region (Iraq)", "Ukrainian regions (17 of 27)"}
HISTORY_NAMES = {"Albania*": "Albania", "Canada*": "Canada", "Netherlands*": "Netherlands", "New Zealand*": "New Zealand",
                 "Norway*": "Norway", "United States*": "United States", "Hong Kong (China)": "Hong Kong, China",
                 "Korea": "Korea, Rep.", "Brunei Darussalam": "Brunei", "Czechia": "Czech Republic",
                 "Chinese Taipei": "Taiwan, China", "North Macedonia": "Macedonia", "Slovak Republic": "Slovakia",
                 "Türkiye": "Turkey", "Viet Nam": "Vietnam"}


def _sheet(path: Path, name: str) -> list:
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return [list(r) for r in book[name].iter_rows(values_only=True)]


def _num(value):
    return float(value) if isinstance(value, (int, float)) else None


def _column(path: Path, name: str, col, digits: int) -> dict:
    rows = _sheet(path, name)
    if col == "PISA 2025":
        col = next(r for r in rows if "PISA 2025" in r).index("PISA 2025")
    return {r[0]: round(float(r[col]), digits) for r in rows
            if r and isinstance(r[0], str) and col < len(r) and _num(r[col]) is not None}


def _japanese_names() -> dict:
    tree = ast.parse((ROOT / "tools" / "build_pisa2025_gender_catalog.py").read_text(encoding="utf-8"))
    return next(ast.literal_eval(n.value) for n in tree.body
                if isinstance(n, ast.Assign) and n.targets[0].id == "JA")


def _factor(dataset_id: str, names: dict) -> dict:
    """教科 → {国名（英語）: 指標の値}。"""
    kind = dataset_id.removeprefix("pisa2025_by_")
    if kind == "escslink":
        return {s: _column(ESCS_FILE, f"Table I.B1.2b.{n}", "PISA 2025", 2) for s, n in zip(SUBJECTS, (27, 26, 25))}
    if kind == "gdp":
        raw = json.loads((SRC / "worldbank" / "gdp_pcap_ppp_2024.json").read_text(encoding="utf-8"))[1]
        values = {r["country"]["value"]: r["value"] for r in raw}
        out = {k: float(round(values[WB_NAMES.get(k, k)])) for k in names
               if k not in PARTIAL and values.get(WB_NAMES.get(k, k)) is not None}
    elif kind == "statehistory":
        rows = _sheet(SRC / "statehist" / "BOP Extended State History Data.xlsx", "statehist summary")
        by_name = {r[1]: r for r in rows[2:] if isinstance(r[0], str) and len(r[0]) == 3}
        out = {}
        for k in names:
            row = by_name.get(HISTORY_NAMES.get(k, k))
            if k in PARTIAL or k == "Serbia" or row is None:
                continue
            periods = [i for i in range(110) if _num(row[2 + i]) and row[2 + i] > 0]
            if periods:
                out[k] = 50.0 * (max(periods) + 1)
    else:
        table, col, digits = {"escs": ("Table I.B1.2b.1", 1, 3), "inclusion": ("Table I.B1.2b.18", 13, 2),
                              "escsvar": ("Table I.B1.2b.18", 4, 3)}[kind]
        out = _column(ESCS_FILE, table, col, digits)
    return {s: out for s in SUBJECTS}


def check_article(article: dict, scores: dict, names: dict) -> tuple:
    """(照合した項目数, 食い違い, 群ごとの得点) を返す。"""
    dataset = article["dataset_id"]
    results = article["sections"]["results"]
    factor = _factor(dataset, names)
    checked, problems, groups_out = 0, [], {}
    for subject in SUBJECTS:
        values = factor[subject]
        keys = [k for k in names if k in values and k in scores[subject]]
        x = [math.log10(values[k]) if dataset.endswith("_gdp") else values[k] for k in keys]
        y = [scores[subject][k] for k in keys]
        order = sorted(range(len(keys)), key=lambda i: (values[keys[i]], names[keys[i]]))
        ranked = [values[keys[i]] for i in order]
        groups = [[], [], []]
        for i in order:
            groups[min(2, ranked.index(values[keys[i]]) * 3 // len(order))].append(i)
        means = [st.fmean(y[i] for i in g) for g in groups]
        between = sum(len(g) * (m - st.fmean(y)) ** 2 for g, m in zip(groups, means))
        within = sum((y[i] - m) ** 2 for g, m in zip(groups, means) for i in g)
        r, fit = st.correlation(x, y), st.linear_regression(x, y)
        resid = {k: b - fit.intercept - fit.slope * a for k, a, b in zip(keys, x, y)}
        paragraph = next(p for p in results.split("\n") if p.startswith(f"【{subject}】"))
        short = lambda v: f"{v:.2f}".replace("0.", ".", 1)
        expected = [(paragraph, f"下位群の平均は{means[0]:.1f}点"), (paragraph, f"中位群は{means[1]:.1f}点"),
                    (paragraph, f"上位群は{means[2]:.1f}点"), (paragraph, f"F={(between / 2) / (within / (len(keys) - 3)):.2f}"),
                    (paragraph, f"r={short(r)}"), (paragraph, f"n={len(keys)}、"),
                    (paragraph, f"η²={short(between / (between + within))}")]
        listed = lambda ks: "、".join(f"{names[k]}（{resid[k]:+.1f}点）" for k in ks)
        expected.append((results, f"{subject}で見込みより高い国・地域は{listed(sorted(resid, key=resid.get, reverse=True)[:3])}、"
                                  f"低い国・地域は{listed(sorted(resid, key=resid.get)[:3])}"))
        if "Japan" in resid:
            expected.append((results, f"{subject}の日本は{scores[subject]['Japan']:.1f}点で"))
        checked += len(expected)
        problems += [f"{subject}: 本文にない値 {e}" for text, e in expected if e not in text]
        groups_out[subject] = [(g, y[i]) for g, members in enumerate(groups) for i in members]
    return checked, problems, groups_out


def r_bayes_factors(groups: dict):
    """教科 → R の anovaBF の値。R が無ければ None。"""
    rscript = JASP / "R" / "bin" / "Rscript.exe"
    if not rscript.exists():
        return None
    with tempfile.TemporaryDirectory() as tmp:
        data, script = Path(tmp) / "d.csv", Path(tmp) / "bf.R"
        with open(data, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["subject", "group", "score"])
            writer.writerows([[i, g, s] for i, subject in enumerate(SUBJECTS) for g, s in groups[subject]])
        script.write_text(
            f'.libPaths(c(list.dirs("{(JASP / "Modules" / "binary_pkgs").as_posix()}", recursive=FALSE), .libPaths()))\n'
            "suppressMessages(library(BayesFactor))\n"
            "d <- read.csv(commandArgs(TRUE)[1])\n"
            "for (s in 0:2) { x <- d[d$subject==s,]; x$group <- factor(x$group)\n"
            "  cat(extractBF(anovaBF(score ~ group, data=x, rscaleFixed=0.5, progress=FALSE))$bf, '\\n') }\n",
            encoding="utf-8")
        done = subprocess.run([str(rscript), str(script), str(data)], capture_output=True, text=True, timeout=600, check=True)
    return dict(zip(SUBJECTS, map(float, done.stdout.split())))


def main() -> int:
    names = _japanese_names()
    scores = {s: _column(SCORE_FILE, f"Table I.B1.2a.{n}", "PISA 2025", 1) for s, n in zip(SUBJECTS, (38, 37, 36))}
    report, failed = {}, False
    for path in sorted((HERE / "articles").glob("*.json")):
        article = json.loads(path.read_text(encoding="utf-8"))
        checked, problems, groups = check_article(article, scores, names)
        doc = compose.load_catalog(article["dataset_id"])
        from_r = r_bayes_factors(groups)
        if from_r is not None:
            for subject in SUBJECTS:
                mine = compose.analyze_subject(doc, subject)["bf_anova"]
                checked += 1
                if not math.isclose(mine, from_r[subject], rel_tol=1e-4):
                    problems.append(f"{subject}: ベイズファクターが R と違う {mine} / {from_r[subject]}")
        report[path.name] = {"date": datetime.now(gate.JST).strftime("%Y-%m-%d"), "content": gate.content_hash(article),
                             "checked": checked, "r_checked": from_r is not None, "problems": problems}
        print(f"{path.name}: 照合 {checked} 項目、食い違い {len(problems)}")
        for problem in problems:
            print("   ", problem)
        failed = failed or bool(problems)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
