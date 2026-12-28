"""先行研究の紹介と、本分析との比較の文。

先行研究の内容は、references.json の引用箇所（と、その要旨）に書かれていることだけを固定の文にする。
本分析の側の数字は、データから計算する。言語モデルは使わない。
"""
import json
from pathlib import Path

import pandas as pd
from scipy import stats

REFERENCES = Path(__file__).with_name("references.json")
MATH, READING, SCIENCE = ("oecd_pisa2025_gender_gap", "oecd_pisa2025_gender_gap_reading", "oecd_pisa2025_gender_gap_science")

_ELSE = ("else2010", "2003年のTIMSSとPISA（69の国・地域、14〜16歳の約49万人）をまとめたメタ分析は、数学の成績の男女差は平均するととても小さい（d<0.15）が、国によるばらつきは大きい（d=-0.42〜0.40）と報告した")
_MARKS = ("marks2008", "PISA 2000の31の国の分析は、読解力と数学の男女差が国の間で強く関連すると報告した")
_OBER = ("oberleiter2023", "PIRLSとTIMSS（1995〜2019年、90の国）の分析は、読解では女子が高い傾向が一貫し、数学と科学ではどちらの向きの差もあり、男女平等が進んだ国ほど差が大きいと報告した")

CLAIMS = {
    "数学": [
        _ELSE,
        ("stoet2013", "PISA 2000〜2009の75の国の分析は、国全体では数学は男子の得点が高く、その差は成績の高い生徒の層で大きいと報告した。また、数学の男女差が小さい国ほど読解力の男女差が大きいという関係を示した"),
        _MARKS,
        ("reilly2015", "アメリカの全米学力調査（NAEP、1990〜2011年）のメタ分析は、12年生の数学で男子が高い小さな差（d=.10）が安定して見られると報告した"),
        _OBER,
        ("furuta2016", "日本の研究では、PISA 2003と2006の日本のデータで、数学の得点に有意な男女差はない一方、数学や科学の学業的自己概念は女子のほうが低いことが報告された"),
        ("isa2014", "日本のある市の小中学生の学力調査の分析は、算数では小学校で明確な男女差がないが、中学校2・3年の数学では男子がやや高くなると報告した"),
    ],
    "読解力": [
        ("stoet2013", "PISA 2000〜2009の75の国の分析は、読解力はすべての国のすべての回で女子の得点が高く、その差は数学の男女差の3倍で、成績の低い生徒の層で大きいと報告した。また、数学の男女差が小さい国ほど読解力の男女差が大きいという関係を示した"),
        ("reilly2012", "PISA 2009の65の国の分析は、読解力は調べたすべての国で女子が高い（全体でd=-.44）と報告した"),
        ("reilly2019", "アメリカの全米学力調査（NAEP）の約30年分の分析は、読解力は女子の得点が高く、12年生の差は小から中程度（d=-.32）で、長い期間にわたって安定していたと報告した"),
        _OBER,
        ("furuta2016", "日本の研究では、PISA 2003と2006の日本のデータで、読解力は両方の年とも女子のほうが明らかに高いことが報告された"),
        ("isa2014", "日本のある市の小中学生の学力調査の分析は、国語では一貫して女子の得点が高いと報告した"),
    ],
    "科学": [
        ("reilly2012", "PISA 2009の65の国の分析は、科学の男女差はOECD諸国では有意でなく、OECD以外の国では女子が高い小さな差（d=-.09）があったと報告した"),
        ("reilly2015", "アメリカの全米学力調査（NAEP、1990〜2011年）のメタ分析は、12年生の科学で男子が高い小さな差（d=.13）が安定して見られると報告した。成績のとても高い層では、男子が女子の2倍を超えたとも報告している"),
        ("baye2016", "1995〜2015年のIEAとPISAの調査を分析した研究は、数学と科学では男子が成績の最も高い層により多く含まれ、分布の端の男女差は平均の差より大きいことが多いと報告した"),
        _OBER,
        ("furuta2016", "日本の研究では、PISA 2003と2006の日本のデータで、科学の得点に有意な男女差はない一方、科学の学業的自己概念は女子のほうが低いことが報告された"),
    ],
}


def references() -> dict:
    return json.loads(REFERENCES.read_text(encoding="utf-8"))["works"]


def keys_for(subject: str) -> list:
    return [key for key, _ in CLAIMS[subject]]


def prior_text(subject: str) -> str:
    works = references()
    body = "".join(f"{text}（{works[key]['cite']}）。" for key, text in CLAIMS[subject])
    return body + "ここで引いた文献の範囲では、国や地域の平均得点と男女差の大きさの関係を、国どうしで直接調べた結果は確認できていない。"


def facts(load_catalog) -> dict:
    """3教科をまたぐ値。"""
    frames = {k: pd.DataFrame(load_catalog(d)["data"]).set_index("国・地域")["男女得点差"]
              for k, d in (("math", MATH), ("reading", READING), ("science", SCIENCE))}
    errors = {k: pd.DataFrame(load_catalog(d)["data"]).set_index("国・地域")["男女得点差の標準誤差"]
              for k, d in (("math", MATH), ("reading", READING), ("science", SCIENCE))}
    both = pd.concat([frames["math"], frames["reading"]], axis=1, join="inner")
    return {
        "cross_n": len(both),
        "cross_r": float(stats.pearsonr(both.iloc[:, 0], both.iloc[:, 1])[0]),
        "ratio": float(frames["reading"].abs().mean() / frames["math"].abs().mean()),
        **{f"us_{k}": float(v["アメリカ"]) for k, v in frames.items()},
        **{f"jp_{k}": float(v["日本"]) for k, v in frames.items()},
        **{f"jpse_{k}": float(v["日本"]) for k, v in errors.items()},
    }


def _side(value: float) -> str:
    return f"{'男子' if value > 0 else '女子'}が{abs(value):.1f}点高い"


def _r(x: float) -> str:
    return f"{x:.2f}".replace("0.", ".", 1)


def japan_text(subject: str, cross: dict) -> str:
    """日本の値と、日本の先行研究との比較。"""
    name = {"数学": "math", "読解力": "reading", "科学": "science"}[subject]
    gap, se = cross[f"jp_{name}"], cross[f"jpse_{name}"]
    times = abs(gap) / (1.96 * se)
    beyond = ("標準誤差の1.96倍を超えない" if times <= 1
              else "標準誤差の1.96倍をわずかに超える" if times < 1.1 else "標準誤差の1.96倍を超える")
    head = f"日本の研究との比較：本分析の日本は{_side(gap)}という値で、差は{beyond}。"
    works = references()
    furuta, isa = works["furuta2016"]["cite"], works["isa2014"]["cite"]
    if subject == "読解力":
        direction = "同じ向き" if gap < 0 else "反対の向き"
        return head + f"女子が高いと報告した日本の研究（{furuta}; {isa}）と{direction}である。"
    differs = "有意な差がないという結果とは異なる" if times > 1 else "有意な差がないという結果と合う"
    text = head + f"PISA 2003と2006を分析した研究（{furuta}）の、{differs}。"
    if subject == "数学":
        text += f"中学校2・3年で男子がやや高いという結果（{isa}）とは{'同じ' if gap > 0 else '反対の'}向きである。"
    return text


def novelty_text(subject: str, n: int, r_abs: float, bf_abs: float) -> str:
    if bf_abs >= 3:
        found = (f"本教科では、平均得点が高い国や地域ほど男女差の大きさが{'小さい' if r_abs < 0 else '大きい'}"
                 f"という相関を支持する証拠が得られた（r={_r(r_abs)}、BF10={bf_abs:.1f}）。")
    else:
        found = f"本教科では、平均得点と男女差の大きさの相関を支持する強い根拠は得られなかった（r={_r(r_abs)}、BF10={bf_abs:.2f}）。"
    return (
        f"本研究で新しい点は次のとおりである。第一に、PISA 2025の{n}の国・地域の公表値を使い、{subject}の男女差を調べた。"
        "第二に、国や地域の平均得点と男女差の関係を、男子－女子の値と、差の大きさ（絶対値）とに分けて調べた。"
        "第三に、事前分布を示したベイズ分析と頑健性の確認を行い、相関がないという仮説が支持される程度も示した。"
        "第四に、公式の原本とプログラムから、同じ結果を作り直せる。\n"
        + found +
        "\nここでいう新しさは、本稿で引いた文献と比べたものであり、PISA 2025を扱った他の研究がないことまでは確認していない。"
    )


def comparison_text(subject: str, key: dict, gaps: pd.Series, cross: dict) -> str:
    return _comparison(subject, key, gaps, cross) + "\n" + japan_text(subject, cross)


def _comparison(subject: str, key: dict, gaps: pd.Series, cross: dict) -> str:
    works = references()
    c = lambda name: works[name]["cite"]
    spread = f"{gaps.min():.1f}点から{gaps.max():.1f}点"
    cross_text = (
        f"同じ{cross['cross_n']}の国・地域で、数学と読解力の男女差（どちらも男子－女子）の相関はr={_r(cross['cross_r'])}だった。"
    ) + (
        f"正の相関は、数学で男子が高い度合いが小さい国ほど、読解力で女子が高い度合いが大きいことを意味し、先行研究（{c('stoet2013')}; {c('marks2008')}）と同じ向きである。"
        if cross["cross_r"] > 0 else
        f"この向きは、先行研究（{c('stoet2013')}; {c('marks2008')}）の報告と異なる。"
    )
    if subject == "数学":
        return (
            f"同じところ：国・地域による男女差の幅は{spread}と大きく、ばらつきが大きいという報告（{c('else2010')}）と合う。"
            f"男子の得点が高い国・地域が{key['boys']}で多いことは、{c('stoet2013')}の報告と同じ向きである。"
            f"アメリカは{_side(cross['us_math'])}という値で、{c('reilly2015')}と{'同じ' if cross['us_math'] > 0 else '反対の'}向きだった。\n"
            f"違うところ：女子の得点が高い国・地域も{key['girls']}あった。\n"
            f"関連する比較：先行研究は、生徒の間では成績の高い層ほど男子が高い差が大きいと報告した（{c('stoet2013')}）。"
            f"本分析の国どうしの比較でも、平均得点と男子－女子の値の相関はr={_r(key['r'])}で同じ向きだったが、調べた単位が違うので、同じ結果とは言えない。"
            + cross_text
        )
    if subject == "読解力":
        return (
            f"同じところ：女子の得点が高い国・地域が{key['girls']}で、女子が高いという先行研究（{c('stoet2013')}; {c('reilly2019')}）と同じ向きである。"
            f"アメリカも{_side(cross['us_reading'])}という値だった。\n"
            f"違うところ：男子の得点が高い国・地域が{key['boys']}あり、すべての国で女子が高いという報告（{c('stoet2013')}）と異なる。"
            f"読解力の男女差の大きさの平均は数学の{cross['ratio']:.1f}倍で、3倍という報告（{c('stoet2013')}）と比べる値である。\n"
            f"関連する比較：先行研究は、生徒の間では成績の低い層ほど読解力の男女差が大きいと報告した（{c('stoet2013')}）。"
            f"本分析の国どうしの比較では、平均得点と差の大きさの相関はr={_r(key['r_abs'])}で、平均の低い国ほど差が大きいという傾向は確認できなかった。調べた単位が違うので、直接の比較はできない。"
            + cross_text
        )
    us_same = "同じ向きだった" if cross["us_science"] > 0 else "反対の向きだった"
    return (
        f"{'同じところ' if cross['us_science'] > 0 else '違うところ'}：アメリカは{_side(cross['us_science'])}という値で、{c('reilly2015')}の報告と{us_same}。\n"
        f"違うところ：国・地域全体では、女子の得点が高いところが{key['girls']}、男子の得点が高いところが{key['boys']}で、"
        f"アメリカの調査で報告された男子が高い差は、多くの国・地域に当てはまる向きではなかった。\n"
        f"本分析で加えたこと：差の大きさ（絶対値）と平均得点の相関はr={_r(key['r_abs'])}だった。引いた文献には、これと直接比べられる結果がない。"
    )


def reference_list(subject: str) -> str:
    works = references()
    chosen = sorted((works[k] for k in keys_for(subject)), key=lambda w: w["reference"])
    return "\n".join(w["reference"] + " " + (f"https://doi.org/{w['doi']}" if w.get("doi") else w["url"]) for w in chosen)
