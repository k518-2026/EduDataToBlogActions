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

_CHIU = ("chiu2005", "41の国の15歳を分析した研究は、家庭・学校・国の資源が多いほど生徒の得点が高く、格差が大きい国や、親の職業が成績に強く関わる学校や国では得点が低い傾向があったと報告した")
_CONDRON = ("condron2011", "PISA 2006などを分析した研究は、豊かな社会の中では平等度の高い国ほど平均の学力が高く、学力がとても低い生徒の割合が小さいと報告した")
_HANUSHEK = ("hanushek2006", "国際調査を使った研究は、早い年齢で生徒を学力で別の学校に分ける制度は教育の不平等を広げると報告し、それほど明確ではないが平均の成績を下げる傾向もあるとした")
_VDW = ("vandewerfhorst2010", "国の教育制度と学力の不平等の研究をまとめた総説は、学校の種類を分ける制度は不平等を大きくし、試験などの標準化は不平等を小さくすると結論した")
_JENKINS = ("jenkins2008", "PISA 2000と2003で27の国を比べた研究は、学校の社会的な分かれ方の大きさは国で違い、学校が生徒を選ぶ仕組みの広がりと関連すると報告した")
_GUTIERREZ = ("gutierrez2020", "PISAの6回分を使った研究は、OECD諸国では裕福な生徒と貧しい生徒の学校の分かれ方はおおむね変わっておらず、住む地域の分かれ方や入学の仕組みなどの構造的な要因が大きいと考えられると論じた")

CLAIMS = {
    "escslink": [_CHIU, _VDW, _SIRIN, _CHMI, _MORI, _TAKI],
    "inclusion": [_JENKINS, _GUTIERREZ, _HANUSHEK, _CHIU, _TAKI],
    "escsvar": [_CHIU, _CONDRON, _VDW, _KONDO],
    "gdp": [_WOESS, _ARAKI, _SIRIN, _HASHINO, _KONDO],
    "escs": [_SIRIN, _CHMI, _WOESS, _KONDO, _TAKI, _MORI],
    "history": [_BORCAN, _WOESS, _ARAKI, _KONDO, _HASHINO],
}

LIMIT_OF_PRIOR = {
    "escslink": "ここで引いた文献は、PISA 2025で、結びつきの強さと平均得点を国・地域の間で比べたものではない。",
    "inclusion": "ここで引いた文献は、PISA 2025の社会的な混ざり具合と平均得点を国・地域の間で比べたものではない。",
    "escsvar": "ここで引いた文献は、PISA 2025の家庭背景のばらつきと平均得点を国・地域の間で比べたものではない。",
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
    if factor in ("escslink", "inclusion", "escsvar"):
        return _equity_comparison(factor, results, c)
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


def _equity_comparison(factor: str, results: dict, c) -> str:
    rs = "、".join(f"{s} r={_r(a['r'])}" for s, a in results.items())
    expected, high, sources, note = {
        "escslink": (-1, "家庭背景と得点の結びつきが強い", ("chiu2005",),
                     f"違うところ（調べた単位と指標）：先行研究（{c('chiu2005')}）は親の職業と成績の関わりを生徒・学校・国の段階に分けて分析したが、本分析はESCSで説明される割合を国・地域の間で比べた。日本の結びつきが弱いという報告（{c('mori2025')}）は国の中の話である。"),
        "inclusion": (1, "学校の中の社会的な混ざり具合が大きい", ("chiu2005", "hanushek2006"),
                      f"違うところ（調べた指標）：学校の分かれ方を比べた研究（{c('jenkins2008')}; {c('gutierrez2020')}）は分かれ方の大きさやその変化を扱い、本分析は平均得点との関係を調べた。制度の研究（{c('hanushek2006')}）が扱うのは学力で学校を分ける制度で、家庭背景の混ざり方そのものではない。"),
        "escsvar": (-1, "家庭背景のばらつきが大きい", ("chiu2005", "condron2011"),
                    f"違うところ（調べた指標）：先行研究（{c('condron2011')}）は経済の平等度を使ったが、本分析は生徒の家庭背景のばらつきを使った。比べる国の範囲も同じではない。"),
    }[factor]
    cites = "; ".join(c(k) for k in sources)
    way = "高い" if expected > 0 else "低い"
    significant = [a["p"] < 0.05 for a in results.values()]
    if all(significant) and all(a["r"] * expected > 0 for a in results.values()):
        head = f"同じところ：3教科とも、{high}国・地域ほど平均得点が{way}傾向があり（{rs}）、先行研究（{cites}）から考えられる向きと同じである。"
    elif all(significant) and all(a["r"] * expected < 0 for a in results.values()):
        head = f"違うところ：3教科とも、{high}国・地域ほど平均得点が{'低い' if expected > 0 else '高い'}傾向があり（{rs}）、先行研究（{cites}）から考えられる向きとは逆だった。"
    elif not any(significant):
        head = f"違うところ：3教科とも、平均得点との直線的な関連ははっきりせず（{rs}）、先行研究（{cites}）から考えられる、{high}ほど得点が{way}という関係は確認できなかった。"
    else:
        head = f"平均得点との関連（{rs}）は、有意かどうかや向きが教科で分かれ、先行研究（{cites}）から考えられる関係がそろって見られたわけではない。"
    return head + "\n" + note


def novelty_text(factor: str, n: int) -> str:
    what = {"gdp": "一人当たりGDP（購買力平価）", "escs": "家庭の社会・経済・文化的背景（ESCS）の国の平均", "history": "国家の歴史の長さ",
            "escslink": "家庭背景と得点の結びつきの強さ", "inclusion": "学校の社会的な混ざり具合の指数", "escsvar": "家庭背景のばらつき"}[factor]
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
