"""数字と結果の文は、言語モデルに書かせず、データからこのプログラムが組み立てる。

今ある型は「国・地域の横断データ：国の特徴で3群に分けた比較と、相関・回帰」の1つ（compose_factor）。
型を増やすときは、compose_<型>() を足して COMPOSERS に登録する。
"""
import json
import math
from pathlib import Path

import numpy as np
from scipy import stats

from verified_paper import prior
from verified_paper.bayes import KAPPAS, MAIN, RSCALE_MAIN, RSCALES, analyze, anova_bf, robustness

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).with_name("data")
SOURCES = Path(__file__).with_name("sources.json")

SUBJECTS = ("数学", "読解力", "科学")
GROUPS = ("下位群", "中位群", "上位群")
SHORT = {"gdp": "一人当たりGDP", "escs": "ESCSの平均", "history": "国家の歴史の長さ",
         "escslink": "家庭背景と得点の結びつきの強さ", "inclusion": "社会的な混ざり具合の指数", "escsvar": "家庭背景のばらつき"}


def load_sources(dataset_id: str) -> dict:
    return json.loads(SOURCES.read_text(encoding="utf-8"))[dataset_id]


def catalog_path(dataset_id: str) -> Path:
    return DATA / f"{dataset_id}.json"


def load_catalog(dataset_id: str) -> dict:
    return json.loads(catalog_path(dataset_id).read_text(encoding="utf-8"))


def predictor(doc: dict, value: float) -> float:
    """相関と回帰に使う値。一人当たりGDPは対数にする。"""
    return math.log10(value) if doc["log"] else float(value)


def thirds(doc: dict, rows: list) -> list:
    """指標の小さい順に並べ、国の数がほぼ同じになるように3つに分ける。同じ値の国は同じ群にする。"""
    ordered = sorted(rows, key=lambda r: (r["指標値"], r["国・地域"]))
    n = len(ordered)
    group_of = {}
    for row in ordered:
        first = next(j for j, other in enumerate(ordered) if other["指標値"] == row["指標値"])
        group_of[row["国・地域"]] = min(2, first * 3 // n)
    return [[r for r in ordered if group_of[r["国・地域"]] == g] for g in range(3)]


def per_subject(doc: dict) -> bool:
    """指標の値が教科ごとに違うデータ。"""
    return any("指標値" not in r for r in doc["data"])


def subset(doc: dict, subject: str) -> list:
    """その教科の得点と指標がそろう行。指標値は、その教科の値を入れて返す。"""
    rows = [dict(r, 指標値=r.get(f"指標値_{subject}", r.get("指標値"))) for r in doc["data"] if r[f"{subject}得点"] is not None]
    return [r for r in rows if r["指標値"] is not None]


def analyze_subject(doc: dict, subject: str) -> dict:
    rows = subset(doc, subject)
    score = np.array([r[f"{subject}得点"] for r in rows])
    x = np.array([predictor(doc, r["指標値"]) for r in rows])
    members = thirds(doc, rows)
    groups = [[r[f"{subject}得点"] for r in g] for g in members]
    f, p_f = stats.f_oneway(*groups)
    between = sum(len(g) * (np.mean(g) - score.mean()) ** 2 for g in groups)
    r, p = stats.pearsonr(x, score)
    slope, intercept = np.polyfit(x, score, 1)
    residual = score - intercept - slope * x
    order = np.argsort(residual)
    names = [row["国・地域"] for row in rows]
    japan = None
    if "日本" in names:
        i = names.index("日本")
        japan = {"residual": float(residual[i]), "score": float(score[i]),
                 "group": next(g for g, group in enumerate(members) if any(m["国・地域"] == "日本" for m in group))}
    main = analyze(float(r), len(rows), MAIN)
    return {
        "n": len(rows),
        "n_groups": [len(g) for g in groups],
        "means": [float(np.mean(g)) for g in groups],
        "sds": [float(np.std(g, ddof=1)) for g in groups],
        "f": float(f), "p_f": float(p_f), "eta2": float(between / np.sum((score - score.mean()) ** 2)),
        "bf_anova": anova_bf(groups),
        "bf_anova_all": [anova_bf(groups, s) for s in RSCALES],
        "r": float(r), "p": float(p), "rho": float(stats.spearmanr(x, score)[0]),
        "slope": float(slope),
        "bf_r": main["bf10"], "median": main["median"], "low": main["low"], "high": main["high"],
        "bf_r_all": [a["bf10"] for _, a in robustness(float(r), len(rows))],
        "above": [(names[i], float(residual[i])) for i in order[::-1][:3]],
        "below": [(names[i], float(residual[i])) for i in order[:3]],
        "japan": japan,
    }


def _strength(r: float) -> str:
    a = abs(r)
    if a < 0.2:
        return "ほとんど相関がなかった"
    size = "弱い" if a < 0.4 else "中程度の" if a < 0.7 else "強い"
    return f"{size}{'正' if r > 0 else '負'}の相関があった"


def _p(p: float) -> str:
    return "p<.001" if p < 0.001 else f"p={p:.3f}".replace("=0.", "=.")


def _d(x: float) -> str:
    text = f"{x:.2f}"
    return text.replace("0.", ".", 1) if abs(x) < 1 else text


def _bf(x: float) -> str:
    if x >= 1000:
        return "1000超"
    if x >= 10:
        return f"{x:.1f}"
    return f"{x:.2f}"


def _range(values: list) -> str:
    low, high = _bf(min(values)), _bf(max(values))
    return f"すべて{low}" if low == high else f"{low}～{high}"


def _kappa(k: float) -> str:
    return "1/3" if abs(k - 1 / 3) < 1e-9 else f"{k:g}"


def _evidence(bf10: float, yes: str, no: str) -> str:
    """ベイズファクターの言い表し方（よく使われる目安の区分）。"""
    size, side = (bf10, yes) if bf10 >= 1 else (1 / bf10, no)
    grade = "弱い" if size < 3 else "中程度の" if size < 10 else "強い" if size < 30 else "非常に強い"
    return f"「{side}」を支持する{grade}証拠"


def _corr_evidence(bf: float) -> str:
    return _evidence(bf, "相関がある", "相関がない")


def _mean_evidence(bf: float) -> str:
    return _evidence(bf, "群の平均に差がある", "群の平均に差がない")


def _ci(r: float, n: int) -> tuple:
    """相関係数の95%信頼区間（フィッシャーの z 変換）。"""
    z, half = math.atanh(r), 1.96 / (n - 3) ** 0.5
    return math.tanh(z - half), math.tanh(z + half)


def _value(doc: dict, v: float) -> str:
    if doc["factor"] == "gdp":
        return f"{v:,.0f}国際ドル"
    if doc["factor"] == "history":
        return f"{v:,.0f}年"
    if doc["factor"] == "escslink":
        return f"{v:.1f}%"
    if doc["factor"] in ("inclusion", "escsvar"):
        return f"{v:.2f}" if doc["factor"] == "escsvar" else f"{v:.1f}"
    return f"{v:+.2f}"


def _order_text(means: list) -> str:
    """3群の平均の並び方。"""
    low, mid, high = means
    if low < mid < high:
        return "指標が大きい群ほど平均得点が高かった"
    if low > mid > high:
        return "指標が大きい群ほど平均得点が低かった"
    if mid >= max(low, high):
        return "中位群の平均得点が高い山なりの形だった"
    if mid <= min(low, high):
        return "中位群の平均得点が低い谷形だった"
    return "指標の大きさの順には並ばなかった"


def _listed(pairs: list) -> str:
    return "、".join(f"{name}（{value:+.1f}点）" for name, value in pairs)


def _group_table_by_subject(doc: dict, results: dict) -> str:
    """指標の値が教科ごとに違うときは、群も範囲も教科ごとに示す。"""
    lines = ["群|" + "|".join(f"{s}の平均（SD、国の数、指標の範囲）" for s in SUBJECTS)]
    members = {s: thirds(doc, subset(doc, s)) for s in SUBJECTS}
    for i, group in enumerate(GROUPS):
        cells = []
        for subject, a in results.items():
            values = [r["指標値"] for r in members[subject][i]]
            cells.append(f"{a['means'][i]:.1f}（{a['sds'][i]:.1f}、{a['n_groups'][i]}、{_value(doc, min(values))}～{_value(doc, max(values))}）")
        lines.append(f"{group}|" + "|".join(cells))
    lines.append("SDは群の中の国どうしの標準偏差。指標の値は教科ごとに違うので、群に入る国・地域も教科ごとに少し違う。")
    return "\n".join(lines)


def _group_table(doc: dict, results: dict) -> str:
    if per_subject(doc):
        return _group_table_by_subject(doc, results)
    lines = ["群|指標の範囲|" + "|".join(f"{s}の平均（SD、国の数）" for s in SUBJECTS)]
    for i, (group, members) in enumerate(zip(GROUPS, thirds(doc, doc["data"]))):
        values = [r["指標値"] for r in members]
        cells = [f"{a['means'][i]:.1f}（{a['sds'][i]:.1f}、{a['n_groups'][i]}）" for a in results.values()]
        lines.append(f"{group}|{_value(doc, min(values))}～{_value(doc, max(values))}|" + "|".join(cells))
    lines.append("SDは群の中の国どうしの標準偏差。指標の範囲は全体を3つに分けたときのもので、教科ごとに欠けた国があると群の境目が少し動く。")
    return "\n".join(lines)


def _compare_table(results: dict) -> str:
    rows = [
        ("国の数", lambda a: str(a["n"])),
        ("3群の差　頻度論：F", lambda a: f"{a['f']:.2f}"),
        ("3群の差　頻度論：p値", lambda a: _p(a["p_f"])),
        ("3群の差　頻度論：η²", lambda a: _d(a["eta2"])),
        ("3群の差　ベイズ：BF10", lambda a: _bf(a["bf_anova"])),
        ("3群の差　ベイズ：BF10の範囲", lambda a: _range(a['bf_anova_all'])),
        ("相関　頻度論：r", lambda a: _d(a["r"])),
        ("相関　頻度論：95%信頼区間", lambda a: "[{}, {}]".format(*map(_d, _ci(a["r"], a["n"])))),
        ("相関　頻度論：p値", lambda a: _p(a["p"])),
        ("相関　ベイズ：ρの事後中央値", lambda a: _d(a["median"])),
        ("相関　ベイズ：95%信用区間", lambda a: f"[{_d(a['low'])}, {_d(a['high'])}]"),
        ("相関　ベイズ：BF10", lambda a: _bf(a["bf_r"])),
        ("相関　ベイズ：BF10の範囲", lambda a: _range(a['bf_r_all'])),
    ]
    lines = ["項目|" + "|".join(SUBJECTS)]
    lines += [name + "|" + "|".join(make(a) for a in results.values()) for name, make in rows]
    for subject, a in results.items():
        lines.append(f"{subject}：3群の差は{'有意' if a['p_f'] < 0.05 else '有意でない'}（頻度論）、{_mean_evidence(a['bf_anova'])}（ベイズ）。"
                     f"相関は{'有意' if a['p'] < 0.05 else '有意でない'}（頻度論）、{_corr_evidence(a['bf_r'])}（ベイズ）。")
    lines.append("BF10の範囲は、事前分布の幅を変えた場合の最小と最大である。p値とBF10は答えている問いが違うので、数の大きさを直接は比べられない。")
    return "\n".join(lines)


def _robust_text(label: str, values: list, names: list, evidence) -> str:
    kinds = {evidence(v) for v in values}
    if len(kinds) == 1:
        verdict = "どの幅でも区分は同じだった"
    elif min(values) < 1 < max(values):
        verdict = "幅によって支持する側が入れ替わり、結論は事前分布に左右される"
    else:
        verdict = "支持する側は同じだが、証拠の強さの区分は幅によって変わった"
    return f"{label}のBF10は" + "、".join(f"{n}で{_bf(v)}" for n, v in zip(names, values)) + f"で、{verdict}。"


def compose_factor(doc: dict) -> dict:
    """国の特徴で分ける型。返り値は、節の本文と、別の方法で検算するための主要な値。"""
    factor, name = doc["factor"], doc["factor_name"]
    short = SHORT[factor]
    results = {s: analyze_subject(doc, s) for s in SUBJECTS}
    total = len(doc["data"])
    x_name = f"{short}（常用対数）" if doc["log"] else short

    measure = {
        "gdp": "一人当たりGDPは、世界銀行が公表する購買力平価の値（2021年基準の国際ドル、2024年）である。値の偏りが大きいので、相関と回帰には常用対数にして使った。",
        "escs": "ESCSは、PISAが生徒への質問から作る、親の職業・親の学歴・家庭の持ち物をまとめた指標で、値が大きいほど家庭の背景が恵まれていることを表す。ここでは国・地域の平均を使った。親の所得そのものではない。",
        "history": "国家の歴史の長さは、Borcan・Olsson・Puttermanのデータで、部族を超える政府が現在の国の領域にあった最初の50年の区切りから2000年までの年数とした。途中の中断や外国による支配は考えていない。同じ表の指数（中断や支配を重みづけしたもの）でも相関を確かめた。",
        "escslink": "指標は、各国・地域で、生徒の得点のばらつきのうちESCS（親の職業・親の学歴・家庭の持ち物をまとめたPISAの指標）で説明される割合である。値が大きいほど、家庭背景と得点の結びつきが強い。教科ごとの公表値を使った。",
        "inclusion": "指標は、OECDが公表する社会的な混ざり具合の指数で、生徒の家庭背景（ESCS）のばらつきのうち学校の中にある割合を表す。値が大きいほど、家庭背景の違う生徒が同じ学校で学んでいる。",
        "escsvar": "指標は、各国・地域の中の生徒の家庭背景（ESCS）の分散である。値が大きいほど、国の中の家庭背景の違いが大きい。",
    }[factor]
    excluded = f"次の国・地域は対象から除いた：{'、'.join(doc['excluded'])}。" if doc["excluded"] else ""
    methodology = (
        f"対象は、{name}と平均得点がそろう{total}の国・地域である（教科によって数が少し違う）。{excluded}"
        f"平均得点はPISA 2025の公表値（数学・読解力・科学）を使った。{measure}"
        f"第一に、{short}の小さい順に並べて、国の数がほぼ同じになるように下位群・中位群・上位群に分け、群の平均得点を一元配置分散分析で比べた。"
        f"第二に、{x_name}と平均得点のピアソンの相関係数と、回帰直線を求めた。\n"
        "ベイズ統計でも同じ問いを調べた。3群の比較では、群の効果（標準化した値）に多変量コーシー事前分布を置く方法（Rouderら、2012年）を使い、"
        f"尺度は{RSCALE_MAIN}（統計ソフトJASPの初期設定と同じ）を主とし、{'、'.join(f'{s:g}' for s in RSCALES)}でも計算した。"
        "相関では、相関係数ρが0という帰無仮説と、0でないという対立仮説を比べた。対立仮説のρの事前分布は-1から1の範囲に引き伸ばしたベータ分布 Beta(1/κ, 1/κ) とし、"
        f"κ=1（一様分布）を主とし、κ={'、'.join(_kappa(k) for k in KAPPAS)}でも計算した。"
        "BF10は、対立仮説が帰無仮説の何倍データに支持されるかを表す。"
    )

    paragraphs, bayes = [], []
    per, unit = {"gdp": ("一人当たりGDPが10倍になるごとに", 1), "history": ("国家の歴史が1000年長いごとに", 1000),
                 "escs": ("ESCSの平均が1大きいごとに", 1), "escslink": ("ESCSで説明される割合が10ポイント大きいごとに", 10),
                 "inclusion": ("指数が10大きいごとに", 10), "escsvar": ("ESCSの分散が0.5大きいごとに", 0.5)}[factor]
    for subject, a in results.items():
        low, high = _ci(a["r"], a["n"])
        paragraphs.append(
            f"【{subject}】下位群の平均は{a['means'][0]:.1f}点、中位群は{a['means'][1]:.1f}点、上位群は{a['means'][2]:.1f}点で、{_order_text(a['means'])}"
            f"（F={a['f']:.2f}、{_p(a['p_f'])}、η²={_d(a['eta2'])}）。"
            f"{x_name}と平均得点には{_strength(a['r'])}（r={_d(a['r'])}、95%信頼区間 [{_d(low)}, {_d(high)}]、n={a['n']}、{_p(a['p'])}）。"
            f"順位相関（スピアマン）は{_d(a['rho'])}だった。回帰直線の傾きは、{per}平均得点が{a['slope'] * unit:+.1f}点だった。"
        )
        bayes.append(
            f"【{subject}】3群の比較はBF10={_bf(a['bf_anova'])}で、{_mean_evidence(a['bf_anova'])}だった。"
            f"相関はBF10={_bf(a['bf_r'])}で、{_corr_evidence(a['bf_r'])}だった。ρの事後中央値は{_d(a['median'])}、95%信用区間は[{_d(a['low'])}, {_d(a['high'])}]だった。"
            + _robust_text("3群の比較", a["bf_anova_all"], [f"尺度{s:g}" for s in RSCALES], _mean_evidence)
            + _robust_text("相関", a["bf_r_all"], [f"κ={_kappa(k)}" for k in KAPPAS], _corr_evidence)
        )

    results_text = "\n".join(paragraphs)
    if factor == "history":
        extra = []
        for subject in SUBJECTS:
            rows = subset(doc, subject)
            r, p = stats.pearsonr([row["国家の歴史の指数"] for row in rows], [row[f"{subject}得点"] for row in rows])
            extra.append(f"{subject}でr={_d(float(r))}（{_p(float(p))}）")
        results_text += "\n年数の代わりに指数を使うと、相関は" + "、".join(extra) + "だった。"
    residual_lines = [
        f"回帰直線は、{short}から見込まれる得点の目安になる。{subject}で見込みより高い国・地域は{_listed(a['above'])}、低い国・地域は{_listed(a['below'])}だった。"
        if subject == SUBJECTS[0] else
        f"{subject}で見込みより高い国・地域は{_listed(a['above'])}、低い国・地域は{_listed(a['below'])}だった。"
        for subject, a in results.items()
    ]
    japan_lines = [
        f"{subject}の日本は{a['japan']['score']:.1f}点で{GROUPS[a['japan']['group']]}に入り、見込みとの差は{a['japan']['residual']:+.1f}点だった。"
        for subject, a in results.items() if a["japan"]
    ]
    results_text += "\n\n" + "\n".join(residual_lines) + "\n" + "".join(japan_lines)

    limitations = (
        "国・地域の平均値どうしの関係であり、生徒一人一人についての関係は分からない。相関や群の差は因果関係を示さない。"
        + {
            "gdp": "一人当たりGDPは国の経済活動の大きさで、家庭の所得や教育に使ったお金ではない。2024年の一時点の値で、値が特に大きい小さな国・地域も含む。",
            "escs": "ESCSは生徒の回答から作った指標で、親の所得は含まれない。同じ調査の生徒の回答と得点の集計であり、国による回答の仕方の違いがありうる。",
            "history": "国家の歴史の長さは2000年までの値で、現在の国の領域に当てはめた近似である。年数の数え方を変えると群の分け方も変わる。一部の国・地域は表にない。",
            "escslink": "この指標は国・地域の中の関係の強さで、生徒一人一人の得点が家庭で決まることを意味しない。指標も得点も同じ調査の同じ生徒の集まりから計算されている。",
            "inclusion": "この指数は学校の中の混ざり方を家庭背景の分散で表したもので、学級の中の混ざり方や、混ざることで生徒がどう学ぶかは分からない。学校制度や住む地域の違いと分けられない。",
            "escsvar": "ESCSは生徒の回答から作った指標で、親の所得は含まれない。ばらつきは国・地域の経済の大きさや学校に通う生徒の割合とも関係しうる。",
        }[factor]
        + "3つの教科と2種類の分析を行ったことの影響は補正していない。国・地域は無作為に選んだ標本ではないので、p値やベイズファクターは目安である。"
        "調査の標本抽出基準について注意がついた国・地域も含んでいる。\n\n"
        "今後の課題は次のとおりである。第一に、経済力・家庭の背景・国の歴史を同じ分析に入れ、互いの影響を取り除いた関係を調べる。"
        "第二に、PISAの過去の回も使い、同じ国の中の変化を追う。"
        "第三に、生徒ごとのデータを使い、国の中の格差と国の間の違いを分けて調べる。"
        "第四に、教育支出や授業時間、学校制度などの指標を加える。"
        "第五に、値が大きく外れた国・地域を除いた場合にも結果が保たれるかを確かめる。"
    )

    source = load_sources(doc["id"])
    sections = {
        "methodology": methodology,
        "results": results_text,
        "group_table": _group_table(doc, results),
        "bayes": "\n".join(bayes),
        "table": _compare_table(results),
        "limitations": limitations,
        "sources": "\n".join(
            [f"説明のページ: {url}" for url in source["pages"]]
            + [f"データ（{f['tables']}）: {f['url']}" for f in source["files"]]
            + [f"取得した原本を確認した日: {doc['verification']['checked_on']}。分析に使った数値は、この原本からプログラムで取り出したもので、手で入力した値はない。"]
        ),
        "prior": prior.prior_text(factor),
        "comparison": prior.comparison_text(factor, results),
        "novelty": prior.novelty_text(factor, total),
        "references": prior.reference_list(factor),
        "figure_note": (
            f"図　{x_name}と平均得点の散布図（A 数学、B 読解力、C 科学）。点は国・地域（国の数は図の中の n、公表値）。"
            "色は3群を、ひし形は日本を表す。線は回帰直線、帯は回帰直線の95%信用区間で、切片・傾き・誤差に情報のない事前分布を置いた計算である"
            "（相関係数の事前分布とは別）。"
        ),
        "abstract": (
            f"PISA 2025の{total}の国・地域を{name}で3群に分けて平均得点を比べ、相関と回帰も調べた。"
            + "".join(
                f"{subject}では{_order_text(a['means'])}（相関r={_d(a['r'])}、3群の比較のBF10={_bf(a['bf_anova'])}、相関のBF10={_bf(a['bf_r'])}）。"
                for subject, a in results.items())
            + "国・地域の集計値の分析であり、因果関係は分からない。"
        ),
    }
    key = {subject: {k: a[k] for k in ("n", "n_groups", "means", "f", "eta2", "r", "slope", "bf_anova_all", "bf_r_all")}
           for subject, a in results.items()}
    return {"sections": sections, "key": key, "names": [r["国・地域"] for r in doc["data"]]}


COMPOSERS = {name: compose_factor for name in ("pisa2025_by_gdp", "pisa2025_by_escs", "pisa2025_by_statehistory",
                                              "pisa2025_by_escslink", "pisa2025_by_inclusion", "pisa2025_by_escsvar")}
COMPUTED = ("abstract", "prior", "novelty", "methodology", "results", "group_table", "figure_note", "bayes", "table",
            "comparison", "limitations", "sources", "references")
WRITTEN = ("background", "discussion")
