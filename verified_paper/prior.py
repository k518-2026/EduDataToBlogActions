"""先行研究の紹介と、本分析との比較の文。

先行研究の内容は、references.json の引用箇所（と、その要旨）に書かれていることだけを固定の文にする。
本分析の側の数字は、データから計算する。言語モデルは使わない。
"""
import json
from pathlib import Path

REFERENCES = Path(__file__).with_name("references.json")

_WOESS = ("woessmann2016", "国際学力調査に見られる国どうしの差を整理した研究は、教育支出や学級規模の違いが差を説明する役割は限られ、教員の質、授業時間、学校制度の仕組みの違いが重要だと論じた")
_ARAKI = ("araki2026", "PISAの77の国・地域の約20年分を分析した研究は、国どうしを比べると一人当たりGDPと得点に正の関連がある一方、同じ国の中の変化では経済成長が得点の低下と結びつくと報告した")
_SIRIN = ("sirin2005", "1990〜2000年に発表された研究をまとめたメタ分析（74の独立した標本）は、家庭の社会経済的地位と学力には中程度から強い関連があり、その大きさは分析の単位や指標の測り方で変わると報告した")
_CHMI = ("chmielewski2019", "100の国、約580万人の約50年分の調査をまとめた研究は、家庭の社会経済的地位による学力の差が、対象の国の多くで広がってきたと報告した")
_BORCAN = ("borcan2018", "国家の歴史を約6千年分まとめた研究は、国家の経験の蓄積と現在の経済発展の間に、中くらいの国が高くなる山なりの関係があると報告した")
_KONDO = ("kondo2012", "日本の研究では、PISA 2009の41の国の分析から、経済水準が上がっても学力の階層差は単純には縮まらないと論じられている")
_TAKI = ("taki2010", "PISA 2003を使った日本の研究は、出身階層と学力の関連の形が学校制度の型によって大きく異なると報告した")
_HASHINO = ("hashino2009", "OECD加盟国のPISA 2000と2003を使った日本の研究は、教育支出が増えると平均得点が上がる関係があるが、その効果は支出が多いほど小さくなると報告した")
_MORI = ("mori2025", "PISA 2022を使った日本の研究は、日本では社会経済文化的背景と数学の得点の関連が他の国と比べて弱いと報告した")

CLAIMS = {
    "gdp": [_WOESS, _ARAKI, _SIRIN, _HASHINO, _KONDO],
    "escs": [_SIRIN, _CHMI, _WOESS, _KONDO, _TAKI, _MORI],
    "history": [_BORCAN, _WOESS, _ARAKI, _KONDO, _HASHINO],
}

LIMIT_OF_PRIOR = {
    "gdp": "ここで引いた文献は、PISA 2025の得点と国の経済力を比べたものではない。",
    "escs": "ここで引いた文献は、PISA 2025の国の平均どうしを、家庭の背景の平均で比べたものではない。",
    "history": "ここで引いた文献の範囲では、国家の歴史の長さと学力調査の得点を直接調べた結果は確認できていない。国家の歴史の研究は、主に経済発展との関係を扱っている。",
}


def references() -> dict:
    return json.loads(REFERENCES.read_text(encoding="utf-8"))["works"]


def keys_for(factor: str) -> list:
    return [key for key, _ in CLAIMS[factor]]


def prior_text(factor: str) -> str:
    works = references()
    return "".join(f"{text}（{works[key]['cite']}）。" for key, text in CLAIMS[factor]) + LIMIT_OF_PRIOR[factor]


def _r(x: float) -> str:
    return f"{x:.2f}".replace("0.", ".", 1)


def comparison_text(factor: str, results: dict) -> str:
    works = references()
    c = lambda key: works[key]["cite"]
    rs = "、".join(f"{s} r={_r(a['r'])}" for s, a in results.items())
    positive = all(a["r"] > 0 and a["p"] < 0.05 for a in results.values())
    unclear = all(a["p"] >= 0.05 for a in results.values())
    humped = [s for s, a in results.items() if a["means"][1] > max(a["means"][0], a["means"][2])]
    if factor == "gdp":
        head = (
            f"同じところ：3教科とも、一人当たりGDPが大きい国・地域ほど得点が高い傾向があり（{rs}）、国どうしの比較で正の関連を報告した研究（{c('araki2026')}）と同じ向きである。"
            if positive else
            f"違うところ：3教科をそろって見ると、一人当たりGDPと得点の正の関連ははっきりせず（{rs}）、国どうしの比較で正の関連を報告した研究（{c('araki2026')}）とは一致しない。"
        )
        rest = sorted(1 - a["r"] ** 2 for a in results.values())
        return (head + "\n"
                f"得点の国・地域間のばらつきのうち、回帰直線で説明されない割合は、教科により{rest[0] * 100:.0f}%～{rest[-1] * 100:.0f}%だった。"
                f"経済力や支出のほかに学校の仕組みが重要だという議論（{c('woessmann2016')}; {c('hashino2009')}）と矛盾しない。\n"
                f"比べられないところ：同じ国の中の経年変化（{c('araki2026')}）は、本分析では調べていない。")
    if factor == "escs":
        head = (
            f"同じところ：3教科とも、ESCSの平均が高い国・地域ほど得点が高く（{rs}）、家庭の社会経済的地位と学力の関連を報告した研究（{c('sirin2005')}; {c('chmielewski2019')}）と同じ向きである。"
            if positive else
            f"違うところ：3教科をそろって見ると、ESCSの平均と得点の正の関連ははっきりせず（{rs}）、生徒や学校の単位で関連を報告した研究（{c('sirin2005')}）とは一致しない。"
        )
        return (head + "\n"
                f"違うところ（調べた単位）：先行研究（{c('sirin2005')}; {c('chmielewski2019')}）は生徒や学校の間の差を扱い、本分析は国・地域の平均どうしを比べたので、関連の大きさは直接には比べられない。\n"
                f"日本については、社会経済文化的背景と得点の関連が弱いという報告（{c('mori2025')}）があるが、これは国の中の生徒の間の話であり、本分析の国どうしの比較とは別の問いである。")
    shape = (
        f"中位群が高い山なりの形は{'・'.join(humped)}で見られ、経済発展について山なりの関係を報告した研究（{c('borcan2018')}）と形が似ている。ただし本分析の結果の指標は経済ではなく得点である。"
        if humped else
        f"経済発展について報告された山なりの形（{c('borcan2018')}）は、本分析の3群の得点では見られなかった。"
    )
    head = f"国家の歴史の長さと得点の相関は{rs}で、" + ("3教科とも有意ではなかった。" if unclear else
           "3教科とも有意だった。" if all(a["p"] < 0.05 for a in results.values()) else "有意かどうかは教科で分かれた。")
    return (head + "\n" + shape + "\n"
            f"学力の国どうしの差は学校制度の仕組みと関わるという議論（{c('woessmann2016')}）があり、国の歴史だけで得点を説明できるとは言えない。")


def novelty_text(factor: str, n: int) -> str:
    what = {"gdp": "一人当たりGDP（購買力平価）", "escs": "家庭の社会・経済・文化的背景（ESCS）の国の平均", "history": "国家の歴史の長さ"}[factor]
    return (
        f"本研究で新しい点は次のとおりである。第一に、PISA 2025の{n}の国・地域の公表値を、{what}と結びつけて調べた。"
        "第二に、3群の比較と相関・回帰の両方を、3つの教科で同じ手順で行った。"
        "第三に、事前分布を示したベイズ分析と頑健性の確認を行い、頻度論の結果と並べて示した。"
        "第四に、公式の原本とプログラムから、同じ結果を作り直せる。\n"
        "ここでいう新しさは、本稿で引いた文献と比べたものであり、PISA 2025を扱った他の研究がないことまでは確認していない。"
    )


def reference_list(factor: str) -> str:
    works = references()
    chosen = sorted((works[k] for k in keys_for(factor)), key=lambda w: w["reference"])
    return "\n".join(w["reference"] + " " + (f"https://doi.org/{w['doi']}" if w.get("doi") else w["url"]) for w in chosen)
