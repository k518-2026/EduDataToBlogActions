"""数字と結果の文は、言語モデルに書かせず、データからこのプログラムが組み立てる。

今ある型は「国・地域の横断データ：二つの群の得点差」（PISA 2025 数学の男女差）の1つ。
型を増やすときは、compose_<型>() を足して COMPOSERS に登録する。
"""
import json
from pathlib import Path

import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "catalog"


def load_catalog(dataset_id: str) -> dict:
    return json.loads((CATALOG / f"{dataset_id}.json").read_text(encoding="utf-8"))


def _strength(r: float) -> str:
    a = abs(r)
    if a < 0.2:
        return "ほとんど相関がなかった"
    size = "弱い" if a < 0.4 else "中程度の" if a < 0.7 else "強い"
    return f"{size}{'正' if r > 0 else '負'}の相関があった"


def _p(p: float) -> str:
    return "p<.001" if p < 0.001 else f"p={p:.3f}".replace("=0.", "=.")


def _d(x: float) -> str:
    return f"{x:.2f}".replace("0.", ".", 1) if abs(x) < 1 else f"{x:.2f}"


def compose_gap(doc: dict) -> dict:
    """男女得点差の型。返り値は、節の本文と、別の方法で検算するための主要な値。"""
    df = pd.DataFrame(doc["data"])
    n = len(df)
    gap, score, se = df["男女得点差"], df["数学得点"], df["男女得点差の標準誤差"]
    boys = int((gap > 0).sum())
    girls = int((gap < 0).sum())
    clear = gap.abs() > 1.96 * se
    boys_clear = int((clear & (gap > 0)).sum())
    girls_clear = int((clear & (gap < 0)).sum())
    r, p = stats.pearsonr(score, gap)
    z, half = 0.5 * __import__("math").log((1 + r) / (1 - r)), 1.96 / (n - 3) ** 0.5
    low, high = (__import__("math").tanh(z - half), __import__("math").tanh(z + half))
    r_abs, p_abs = stats.pearsonr(score, gap.abs())
    ordered = df.sort_values("男女得点差", ascending=False)
    top = "、".join(f"{a}（{b:.1f}点）" for a, b in zip(ordered["国・地域"][:3], ordered["男女得点差"][:3]))
    bottom = "、".join(f"{a}（{b:.1f}点）" for a, b in zip(ordered["国・地域"][::-1][:3], ordered["男女得点差"][::-1][:3]))
    japan = df[df["国・地域"] == "日本"].iloc[0]
    japan_rank = int((gap > japan["男女得点差"]).sum()) + 1
    link = (
        "この相関は、偶然では説明しにくい大きさだった。" if p < 0.05
        else "この相関は、偶然の範囲でも起こりうる大きさだった。"
    )
    sections = {
        "methodology": (
            f"{doc['source_name']} の公表値を使った。対象は{n}の国・地域である。男女得点差は、男子の平均得点から女子の平均得点を引いた値とした。"
            "差が標準誤差の1.96倍を超えるかどうかを国・地域ごとに調べた。平均得点と男女得点差の関係は、ピアソンの積率相関係数で調べた。"
        ),
        "results": (
            f"男子の得点が高い国・地域は{boys}、女子の得点が高い国・地域は{girls}だった。"
            f"そのうち差が標準誤差の1.96倍を超えたのは、男子が高い側で{boys_clear}、女子が高い側で{girls_clear}だった。"
            f"男子が高い差が大きいのは、{top}だった。女子が高い差が大きいのは、{bottom}だった。"
            f"日本の差は{japan['男女得点差']:.1f}点で、差の大きい順に{n}の国・地域の中で{japan_rank}番目だった（男子－女子の値の順）。\n\n"
            f"平均得点と男女得点差（男子－女子）の間には、{_strength(r)}（r={_d(r)}、95%信頼区間 [{_d(low)}, {_d(high)}]、n={n}、{_p(p)}）。{link}"
            f"どちらが高いかを区別しない差の大きさ（絶対値）と平均得点の間には、{_strength(r_abs)}（r={_d(r_abs)}、{_p(p_abs)}）。"
        ),
        "limitations": (
            "国・地域の平均値どうしの関係であり、生徒一人一人についての関係は分からない。相関は因果関係を示さない。"
            "国・地域ごとに差を判定しており、判定を重ねることの影響は補正していない。調査の標本抽出基準について注意がついた国・地域も含んでいる。"
        ),
    }
    sections["abstract"] = (
        f"{doc['source_name']} の{n}の国・地域の公表値を使い、数学の男女得点差と平均得点の関係を調べた。"
        f"男子の得点が高い国・地域は{boys}、女子が高い国・地域は{girls}だった。"
        f"平均得点と男女得点差（男子－女子）の間には、{_strength(r)}（r={_d(r)}、{_p(p)}）。"
        f"差の大きさ（絶対値）と平均得点の間には、{_strength(r_abs)}（r={_d(r_abs)}、{_p(p_abs)}）。国・地域の集計値の分析であり、因果関係は分からない。"
    )
    key = {"n": n, "boys": boys, "girls": girls, "boys_clear": boys_clear, "girls_clear": girls_clear,
           "r": float(r), "r_abs": float(r_abs), "japan": float(japan["男女得点差"]), "japan_rank": japan_rank}
    return {"sections": sections, "key": key, "names": list(df["国・地域"])}


COMPOSERS = {"oecd_pisa2025_gender_gap": compose_gap}
COMPUTED = ("abstract", "methodology", "results", "limitations")
WRITTEN = ("background", "discussion")
