"""投稿前の関所。6つの層を全部通った論文だけが「投稿してよい」になる。

    python -m verified_paper.gate check   <article.json>   全部の層を調べる
    python -m verified_paper.gate build   <article.json>   データから計算する節を書き直す
    python -m verified_paper.gate lock    <dataset_id>     検証済みデータと原本の指紋を記録する
    python -m verified_paper.gate approve <article.json>   人が読んで承認する（中身が変わると無効になる）

1 データ: 検証済みで、記録した指紋から変わっていない
2 数字の節: データから作り直した文と1文字も違わない
3 検算: 別の方法（標準ライブラリ）で計算した値と一致する
4 文章の節: モデルや人が書く文に、数字・国名・言い切り・因果の言葉がない
5 独立した確認: 書き手とは別の確認役が、文章の節の全文を「結果で支えられる」と判定した記録がある
6 人の承認: 今の中身そのものを人が承認した
"""
import hashlib
import json
import math
import re
import statistics
import sys
from functools import partial
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from datetime import datetime, timedelta, timezone
from pathlib import Path

from verified_paper import figure
from verified_paper.bayes import KAPPAS, RSCALES
from tools import build_pisa2025_country_catalog
from verified_paper import prior
from verified_paper.compose import COMPOSERS, COMPUTED, ROOT, SOURCES, SUBJECTS, WRITTEN, catalog_path, load_catalog, load_sources

LOCKS = Path(__file__).with_name("locks.json")
# 公表元の原本から作り直す関数。ここに無いデータは使えない。
BUILDERS = {dataset: partial(build_pisa2025_country_catalog.build, dataset) for dataset in build_pisa2025_country_catalog.FACTORS}
# 取得元として認める公式サイト
OFFICIAL_HOSTS = {"www.oecd.org", "stat.link", "api.worldbank.org", "data.worldbank.org"}
# 公開の置き場所にあるデータは、サイトごと認めず、この住所そのものだけを認める（国家の歴史の研究者が公開しているもの）
OFFICIAL_URLS = {
    "https://sites.google.com/site/econolaols/extended-state-history-index",
    "https://drive.google.com/uc?export=download&id=1OExJ70t0YBzlV1vhUE11bbQTW8tJH7cW",
}
JST = timezone(timedelta(hours=9))
NUMBER = re.compile(r"[0-9０-９]|[%％]|[一二三四五六七八九十百千万]+(?=割|倍|分の|点|人|か国|年|位|番)")
FORBIDDEN = {
    "言い切り・順位": ["最も", "もっとも", "唯一", "初めて", "一番", "すべての", "例外なく", "必ず", "明らかに", "証明"],
    "量の言い換え": ["半数", "半分", "過半", "大多数", "ほとんど", "大半", "倍増", "急増", "激減"],
    "因果": ["原因", "によって", "ことにより", "影響を与え", "影響している", "もたらし", "引き起こ", "効果があ", "高める", "下げる"],
    "根拠のない調査の装い": ["調査した結果", "実験", "インタビュー", "有意"],
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def file_sha(path: Path) -> str:
    raw = path.read_bytes()
    return hashlib.sha256(raw).hexdigest() if path.suffix != ".json" else sha(raw)


def content_hash(article: dict) -> str:
    body = {k: article.get(k) for k in ("dataset_id", "title", "sections", "review", "figure")}
    return sha(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def computed_hash(article: dict) -> str:
    """確認役が根拠にした、数字の節の指紋。"""
    body = {k: article["sections"].get(k) for k in COMPUTED}
    return sha(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8"))


def _simpson(values: list, step: float) -> float:
    return step / 3 * (values[0] + values[-1] + 4 * sum(values[1:-1:2]) + 2 * sum(values[2:-1:2]))


def _ranks(values: list) -> list:
    """同じ値には平均の順位を与える。"""
    ordered = sorted(values)
    return [ordered.index(v) + (ordered.count(v) + 1) / 2 for v in values]


def bayes_check(r: float, n: int) -> list:
    """κごとの (BF10, BF-0)。bayes.py とは別の式（Jeffreys の積分表示）を、標準ライブラリだけで数値積分する。"""
    cosh = [math.cosh(3.0 * i / 600) for i in range(601)]

    def inner(x):
        return _simpson([(c - x) ** (1 - n) for c in cosh], 3.0 / 600)

    base, half = inner(0.0), 1000
    rhos = [i / half for i in range(-half, half + 1)]
    ratio = [0.0 if abs(p) == 1 else (1 - p * p) ** ((n - 1) / 2) * inner(p * r) / base for p in rhos]
    out = []
    for kappa in KAPPAS:
        a = 1 / kappa
        norm = math.exp((2 * a - 1) * math.log(2) + 2 * math.lgamma(a) - math.lgamma(2 * a))
        f = [0.0 if abs(p) == 1 else v * (1 - p * p) ** (a - 1) / norm for p, v in zip(rhos, ratio)]
        out.append((_simpson(f, 1 / half), 2 * _simpson(f[:half + 1], 1 / half)))
    return out


def sentences(article: dict) -> list:
    out = []
    for name in WRITTEN:
        out += [s.strip() + "。" for s in article["sections"].get(name, "").replace("\n", "").split("。") if s.strip()]
    return out


def check_data(article: dict) -> list:
    dataset = article["dataset_id"]
    locks = json.loads(LOCKS.read_text(encoding="utf-8")) if LOCKS.exists() else {}
    if dataset not in locks:
        return [f"指紋が記録されていないデータです: {dataset}"]
    errors = []
    if load_catalog(dataset).get("verification", {}).get("status") != "verified":
        errors.append("データが検証済み（verified）ではありません")
    for name, expected in locks[dataset].items():
        path = ROOT / name
        if not path.exists() or file_sha(path) != expected:
            errors.append(f"記録した指紋と違います: {name}")
    missing = [f["path"] for f in load_sources(dataset)["files"] if f["path"] not in locks[dataset]]
    errors += [f"指紋を記録していない原本があります: {m}" for m in missing]
    return errors + check_origin(dataset) + check_references(load_catalog(dataset).get("factor"))


def check_origin(dataset: str) -> list:
    """数値が公式の原本から作られたものか。手で作った値や、取得元の分からない値を止める。"""
    if dataset not in BUILDERS:
        return ["公表元の原本から作り直せないデータは使えません"]
    errors = []
    source = load_sources(dataset)
    for url in source["pages"] + [f["url"] for f in source["files"]]:
        official = urlparse(url).scheme == "https" and urlparse(url).hostname in OFFICIAL_HOSTS
        if not official and url not in OFFICIAL_URLS:
            errors.append(f"公式サイトではない取得元です: {url}")
    if BUILDERS[dataset]()["data"] != load_catalog(dataset)["data"]:
        errors.append("カタログの値が、原本から作り直した値と違います")
    return errors


def check_references(factor: str) -> list:
    """引く文献には、書誌・DOI・引用箇所がそろっていること。"""
    works = prior.references()
    errors = []
    for key in prior.keys_for(factor):
        work = works.get(key, {})
        missing = [f for f in ("region", "cite", "year", "title", "reference", "quote") if not work.get(f)]
        if not (work.get("doi") or work.get("url")):
            missing.append("doi/url")
        if missing:
            errors.append(f"文献の記録が足りません: {key} {missing}")
    regions = [works.get(k, {}).get("region") for k in prior.keys_for(factor)]
    if regions.count("海外") < 3 or regions.count("日本") < 1:
        errors.append(f"先行研究が足りません（海外3本以上、日本1本以上）: 海外{regions.count('海外')}本、日本{regions.count('日本')}本")
    return errors


def check_computed(article: dict) -> list:
    doc = load_catalog(article["dataset_id"])
    expected = COMPOSERS[article["dataset_id"]](doc)["sections"]
    errors = [f"データから作った文と違います: {n}" for n in COMPUTED if article["sections"].get(n) != expected[n]]
    errors += figure.check(article.get("figure"), doc)
    extra = set(article["sections"]) - set(COMPUTED) - set(WRITTEN)
    if extra:
        errors.append(f"決めていない節があります（検査を受けない文は載せられません）: {sorted(extra)}")
    return errors


def _solve(m: list, v: list) -> tuple:
    """(解, 行列式)。小さな連立方程式を掃き出し法で解く。"""
    m = [row[:] + [x] for row, x in zip(m, v)]
    size, det = len(m), 1.0
    for i in range(size):
        pivot = max(range(i, size), key=lambda k: abs(m[k][i]))
        if pivot != i:
            m[i], m[pivot], det = m[pivot], m[i], -det
        det *= m[i][i]
        for k in range(i + 1, size):
            f = m[k][i] / m[i][i]
            m[k] = [a - f * b for a, b in zip(m[k], m[i])]
    out = [0.0] * size
    for i in reversed(range(size)):
        out[i] = (m[i][size] - sum(m[i][k] * out[k] for k in range(i + 1, size))) / m[i][i]
    return out, det


def anova_bf_check(groups: list, rscale: float) -> float:
    """3群の BF10。bayes.py とは別の式（群の指示行列と射影、切片の積分）を、標準ライブラリだけで数値積分する。"""
    y = [v for g in groups for v in g]
    n, a = len(y), len(groups)
    grand = statistics.fmean(y)
    centred = [[v - grand for v in g] for g in groups]
    sizes = [len(g) for g in groups]
    sums = [sum(g) for g in centred]
    total = sum(v * v for g in centred for v in g)
    k = [[(1.0 if i == j else 0.0) - 1.0 / a for j in range(a)] for i in range(a)]
    kdk = [[sum(k[i][m] * sizes[m] * k[m][j] for m in range(a)) for j in range(a)] for i in range(a)]
    ks = [sum(k[i][m] * sums[m] for m in range(a)) for i in range(a)]
    kn = [sum(k[i][m] * sizes[m] for m in range(a)) for i in range(a)]

    def integrand(t):
        g = math.exp(t)
        inner = [[(1.0 if i == j else 0.0) + g * kdk[i][j] for j in range(a)] for i in range(a)]
        by_y, det = _solve(inner, ks)
        by_1, _ = _solve(inner, kn)
        yvy = total - g * sum(p * q for p, q in zip(ks, by_y))
        one_y = -g * sum(p * q for p, q in zip(kn, by_y))
        one_one = n - g * sum(p * q for p, q in zip(kn, by_1))
        sse = yvy - one_y ** 2 / one_one
        log_bf = -0.5 * math.log(det) - 0.5 * math.log(one_one / n) - 0.5 * (n - 1) * math.log(sse / total)
        log_prior = 0.5 * math.log(rscale ** 2 / (2 * math.pi)) - 0.5 * t - rscale ** 2 / (2 * g)
        return math.exp(log_bf + log_prior)

    steps = 3000
    return _simpson([integrand(-12 + 37 * i / steps) for i in range(steps + 1)], 37 / steps)


def _thirds_check(rows: list, subject: str) -> list:
    """3群の分け方を、compose.py とは別の書き方で作る。"""
    values = sorted(r["指標値"] for r in rows)
    groups = [[], [], []]
    for r in sorted(rows, key=lambda r: (r["指標値"], r["国・地域"])):
        groups[min(2, values.index(r["指標値"]) * 3 // len(values))].append(r[f"{subject}得点"])
    return groups


def check_recompute(article: dict) -> list:
    doc = load_catalog(article["dataset_id"])
    key = COMPOSERS[article["dataset_id"]](doc)["key"]
    errors = []
    for subject in SUBJECTS:
        rows = [dict(r, 指標値=r[f"指標値_{subject}"] if f"指標値_{subject}" in r else r["指標値"]) for r in doc["data"]]
        rows = [r for r in rows if r[f"{subject}得点"] is not None and r["指標値"] is not None]
        y = [r[f"{subject}得点"] for r in rows]
        x = [math.log(r["指標値"], 10) if doc["log"] else float(r["指標値"]) for r in rows]
        groups = _thirds_check(rows, subject)
        means = [statistics.fmean(g) for g in groups]
        grand = statistics.fmean(y)
        between = sum(len(g) * (m - grand) ** 2 for g, m in zip(groups, means))
        within = sum((v - m) ** 2 for g, m in zip(groups, means) for v in g)
        r = statistics.correlation(x, y)
        mine = key[subject]
        other = {"n": len(rows), "f": (between / 2) / (within / (len(rows) - 3)), "eta2": between / (between + within),
                 "r": r, "slope": statistics.linear_regression(x, y).slope}
        errors += [f"検算と合いません: {subject} {k} {mine[k]} / {v}" for k, v in other.items()
                   if not math.isclose(mine[k], v, rel_tol=1e-9, abs_tol=1e-9)]
        if mine["n_groups"] != [len(g) for g in groups] or any(abs(p - q) > 1e-9 for p, q in zip(mine["means"], means)):
            errors.append(f"3群の平均が検算と合いません: {subject}")
        if any(not math.isclose(p, anova_bf_check(groups, s), rel_tol=1e-4) for p, s in zip(mine["bf_anova_all"], RSCALES)):
            errors.append(f"3群のベイズファクターが検算と合いません: {subject}")
        if any(not math.isclose(p, q[0], rel_tol=1e-4) for p, q in zip(mine["bf_r_all"], bayes_check(r, len(rows)))):
            errors.append(f"相関のベイズファクターが検算と合いません: {subject}")
    return errors


def check_written(article: dict) -> list:
    names = COMPOSERS[article["dataset_id"]](load_catalog(article["dataset_id"]))["names"]
    errors = []
    title = article.get("title", "")
    for label, text in [("title", title)] + [(n, article["sections"].get(n, "")) for n in WRITTEN]:
        if not text.strip():
            errors.append(f"{label}: 空です")
        found = NUMBER.search(text.replace("PISA 2025", "").replace("一人当たり", "").replace("一人一人", "").replace("三つ", "").replace("3群", ""))
        if found:
            errors.append(f"{label}: 数字があります「{found.group()}」（数字は計算する節だけに書く）")
        errors += [f"{label}: 国・地域の名前があります「{c}」" for c in names if c in text]
        for kind, words in FORBIDDEN.items():
            errors += [f"{label}: {kind}の言葉があります「{w}」" for w in words if w in text]
    return errors


def check_review(article: dict) -> list:
    review = article.get("review") or {}
    if not review.get("reviewer") or review.get("reviewer") == article.get("writer"):
        return ["書き手とは別の確認役の記録がありません"]
    if review.get("basis") != computed_hash(article):
        return ["確認のあとで数字の節が変わっています。確認をやり直してください"]
    verdicts = {v["sentence"]: v.get("supported") for v in review.get("sentences", [])}
    return [f"確認されていないか、支えられないと判定された文: {s}" for s in sentences(article) if verdicts.get(s) is not True]


def check_approval(article: dict) -> list:
    approval = article.get("approval") or {}
    if approval.get("sha256") != content_hash(article):
        return ["今の中身に対する人の承認がありません"]
    return []


LAYERS = [("1 データ", check_data), ("2 数字の節", check_computed), ("3 検算", check_recompute),
          ("4 文章の節", check_written), ("5 独立した確認", check_review), ("6 人の承認", check_approval)]


def run(article: dict) -> dict:
    return {name: check(article) for name, check in LAYERS}


def passed(article: dict) -> bool:
    return not any(run(article).values())


def verify_references() -> int:
    """DOI を Crossref に問い合わせ、題名と発行年が記録と合うかを確かめる。"""
    failed = 0
    for key, work in prior.references().items():
        if work["region"] == "日本":  # 日本の論文は、公開ページに題名があるかを確かめる
            url = f"https://doi.org/{work['doi']}" if work.get("doi") else work["url"]
            with urlopen(Request(url, headers={"User-Agent": "verified-paper/1.0"}), timeout=60) as response:
                body = response.read()
                ok = body[:4] == b"%PDF" if url.endswith(".pdf") else work["title"] in body.decode("utf-8", "replace")
            failed += not ok
            print(f"{'一致' if ok else '不一致'}  {key}  {url}")
            continue
        request = Request(f"https://api.crossref.org/works/{work['doi']}", headers={"User-Agent": "verified-paper/1.0"})
        with urlopen(request, timeout=40) as response:
            message = json.load(response)["message"]
        title = " ".join(message.get("title", [""]) + message.get("subtitle", []))
        squash = lambda s: re.sub(r"[^a-z0-9]", "", re.sub(r"<[^>]+>", "", s.lower()))
        years = {message[k]["date-parts"][0][0] for k in ("published-print", "published-online", "published", "issued") if k in message}
        ok = squash(work["title"])[:60] in squash(title) and work["year"] in years
        failed += not ok
        print(f"{'一致' if ok else '不一致'}  {key}  {work['doi']}  {sorted(years)}  {title[:80]}")
    return 1 if failed else 0


def main(command: str, target: str) -> int:
    if command == "lock":
        doc = load_catalog(target)
        if doc.get("verification", {}).get("status") != "verified":
            print("検証済みでないデータは指紋を記録しません")
            return 1
        files = [catalog_path(target), SOURCES, prior.REFERENCES] + [ROOT / f["path"] for f in load_sources(target)["files"]]
        locks = json.loads(LOCKS.read_text(encoding="utf-8")) if LOCKS.exists() else {}
        locks[target] = {f.relative_to(ROOT).as_posix(): file_sha(f) for f in files}
        LOCKS.write_text(json.dumps(locks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"記録しました: {len(files)} ファイル")
        return 0
    if command == "verify-refs":
        return verify_references()
    path = Path(target)
    article = json.loads(path.read_text(encoding="utf-8"))
    if command == "build":
        doc = load_catalog(article["dataset_id"])
        article["sections"].update(COMPOSERS[article["dataset_id"]](doc)["sections"])
        article["figure"] = figure.build(article["dataset_id"], doc)
    elif command == "approve":
        errors = [e for name, check in LAYERS[:-1] for e in check(article)]
        if errors:
            print("承認できません。先に直してください:\n" + "\n".join(errors))
            return 1
        article["approval"] = {"date": datetime.now(JST).strftime("%Y-%m-%d"), "sha256": content_hash(article)}
    elif command == "check":
        result = run(article)
        for name, errors in result.items():
            print(f"{'合格' if not errors else '不合格'}  {name}")
            for e in errors:
                print("      " + e)
        return 0 if not any(result.values()) else 1
    else:
        print(__doc__)
        return 2
    path.write_text(json.dumps(article, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("書き込みました")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 3:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
