"""数字と結果の文は、言語モデルに書かせず、データからこのプログラムが組み立てる。

今ある型は「国・地域の横断データ：二つの群の得点差」（PISA 2025 数学の男女差）の1つ。
型を増やすときは、compose_<型>() を足して COMPOSERS に登録する。
"""
import json
from pathlib import Path

import pandas as pd
from scipy import stats

from verified_paper.bayes import KAPPAS, MAIN, analyze, robustness

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "catalog"
SOURCES = Path(__file__).with_name("sources.json")


def load_sources(dataset_id: str) -> dict:
    return json.loads(SOURCES.read_text(encoding="utf-8"))[dataset_id]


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


def _bf(x: float) -> str:
    return f"{x:.2f}" if x < 10 else f"{x:.1f}"


def _kappa(k: float) -> str:
    return "1/3" if abs(k - 1 / 3) < 1e-9 else f"{k:g}"


def _evidence(bf10: float) -> str:
    """ベイズファクターの言い表し方（よく使われる目安の区分）。"""
    size, side = (bf10, "相関がある") if bf10 >= 1 else (1 / bf10, "相関がない")
    grade = "弱い" if size < 3 else "中程度の" if size < 10 else "強い" if size < 30 else "非常に強い"
    return f"「{side}」を支持する{grade}証拠"


def _bayes_text(label: str, r: float, n: int) -> str:
    main = analyze(r, n, MAIN)
    rows = robustness(r, n)
    tens = [a["bf10"] for _, a in rows]
    negs = [1 / a["bf_neg"] for _, a in rows]
    listed = "、".join(f"κ={_kappa(k)}で{_bf(a['bf10'])}" for k, a in rows)
    kinds = {_evidence(x) for x in tens}
    if len(kinds) == 1:
        verdict = "事前分布の幅を変えても、この区分は変わらなかった。"
    elif min(tens) < 1 < max(tens):
        verdict = "事前分布の幅によって、どちらを支持するかが入れ替わった。結論は事前分布に左右される。"
    else:
        verdict = "支持する側は変わらなかったが、証拠の強さの区分は事前分布の幅によって変わった。"
    return (
        f"【{label}】BF10={_bf(main['bf10'])}（κ=1）で、{_evidence(main['bf10'])}だった。"
        f"相関係数の事後分布の中央値は{_d(main['median'])}、95%信用区間は[{_d(main['low'])}, {_d(main['high'])}]だった。"
        f"頑健性の確認では、BF10は{listed}だった（最小{_bf(min(tens))}、最大{_bf(max(tens))}）。{verdict}"
        f"また、負の相関を仮定する片側の仮説と「相関がない」を比べると、「相関がない」が{_bf(negs[KAPPAS.index(MAIN)])}倍支持された"
        f"（κを変えた範囲では{_bf(min(negs))}倍から{_bf(max(negs))}倍）。"
    )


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
            "あわせてベイズ統計でも調べた。帰無仮説は相関係数ρが0、対立仮説はρが0でないとした。"
            "対立仮説のρの事前分布には、-1から1の範囲に引き伸ばしたベータ分布 Beta(1/κ, 1/κ) を使った。"
            "主な分析はκ=1（-1から1の一様分布。統計ソフトJASPの初期設定と同じ）とし、κ=1/3、1/2、1.5、2でも計算して頑健性を確かめた。"
            "κが小さいほど、ρが0の近くにあると見込む事前分布になる。尤度には、標本相関係数の正確な分布を使った。"
            "BF10は、対立仮説が帰無仮説の何倍データに支持されるかを表す。"
        ),
        "bayes": (
            _bayes_text("男女得点差（男子－女子）と平均得点", r, n) + "\n\n" + _bayes_text("差の大きさ（絶対値）と平均得点", r_abs, n)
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
            "国・地域は無作為に選んだ標本ではないので、p値やベイズファクターは目安である。ベイズ分析は、相関係数の結果を見たあとで追加した。"
        ),
    }
    source = load_sources(doc["id"])
    sections["sources"] = "\n".join(
        [f"報告書: {source['report_url']}"]
        + [f"データ（{f['tables']}）: {f['url']}" for f in source["files"]]
        + [f"取得した原本を確認した日: {doc['verification']['checked_on']}。分析に使った数値は、この原本からプログラムで取り出したもので、手で入力した値はない。"]
    )
    sections["abstract"] = (
        f"{doc['source_name']} の{n}の国・地域の公表値を使い、数学の男女得点差と平均得点の関係を調べた。"
        f"男子の得点が高い国・地域は{boys}、女子が高い国・地域は{girls}だった。"
        f"平均得点と男女得点差（男子－女子）の間には、{_strength(r)}（r={_d(r)}、{_p(p)}）。"
        f"差の大きさ（絶対値）と平均得点の間には、{_strength(r_abs)}（r={_d(r_abs)}、{_p(p_abs)}）。"
        f"ベイズファクターBF10（κ=1）は、男女得点差（男子－女子）で{_bf(analyze(r, n)['bf10'])}、差の大きさで{_bf(analyze(r_abs, n)['bf10'])}だった。"
        "国・地域の集計値の分析であり、因果関係は分からない。"
    )
    key = {"n": n, "boys": boys, "girls": girls, "boys_clear": boys_clear, "girls_clear": girls_clear,
           "r": float(r), "r_abs": float(r_abs), "japan": float(japan["男女得点差"]), "japan_rank": japan_rank}
    for name, value in (("signed", r), ("abs", r_abs)):
        key[f"bayes_{name}"] = [(a["bf10"], a["bf_neg"]) for _, a in robustness(value, n)]
    return {"sections": sections, "key": key, "names": list(df["国・地域"])}


COMPOSERS = {"oecd_pisa2025_gender_gap": compose_gap}
COMPUTED = ("abstract", "methodology", "results", "bayes", "limitations", "sources")
WRITTEN = ("background", "discussion")
