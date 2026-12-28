"""関所を全部通った（人が承認した）論文だけを、WordPress へメールで1本送る。

    python -m verified_paper.post --dry-run    選ばれる論文を表示するだけ
    python -m verified_paper.post              送って台帳 posted.json に記録する

状態は環境変数 POST_STATUS（draft か publish）。未設定は draft（下書き）。
承認済みで未投稿の論文がなければ、何も送らない。
"""
import argparse
import base64
import html
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from mathhistory.post import send, warm
from verified_paper import gate

HERE = Path(__file__).resolve().parent
ARTICLES = HERE / "articles"
LEDGER = HERE / "posted.json"
# 画像は添付せず、この公開リポジトリを配信する URL で読み込む（数学史の投稿と同じ方式）。
RAW = "https://cdn.statically.io/gh/k518-2026/EduDataToBlogActions/main/verified_paper/"
ORDER = (("abstract", "要約"), ("background", "背景"), ("prior", "これまでの研究"), ("novelty", "本研究の新規性（What's New）"),
         ("methodology", "方法"), ("results", "結果"), ("group_table", "3群の平均得点"), ("bayes", "ベイズ統計の結果"), ("table", "頻度論とベイズ統計の比較"), ("comparison", "先行研究との比較"),
         ("discussion", "考察"), ("limitations", "この分析で分からないことと今後の課題"), ("sources", "データの取得元"),
         ("references", "引用文献"))
NOTE = ("この記事の数値・結果・先行研究との比較の文は、公表データと文献の記録からプログラムで組み立てた。"
        "背景と考察はAIが下書きし、投稿前に人が読んで承認した。")


def load_ledger() -> list:
    return json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else []


def candidates(paths: list, ledger: list) -> tuple:
    """(送ってよい論文, 止めた理由)。公開したデータと、同じ中身の下書きは二度送らない。"""
    published = {e["dataset_id"] for e in ledger if e["status"] == "publish"}
    sent = {e["sha256"] for e in ledger}
    ready, stopped = [], {}
    for path in sorted(paths):
        article = json.loads(path.read_text(encoding="utf-8"))
        if article["dataset_id"] in published or article.get("approval", {}).get("sha256") in sent:
            continue
        errors = [f"{layer}: {e}" for layer, found in gate.run(article).items() for e in found]
        if errors:
            stopped[path.name] = errors
        else:
            ready.append((path, article))
    return ready, stopped


def subject_header(title: str) -> str:
    """件名を、日本語の文字どうしの間だけで区切って符号化する。

    WordPress は、区切りの隣が英数字だと空白を入れる（「PISA 2 025」「（ PISA」になった実例がある）。
    """
    chunks = [""]
    # 区切ってよいのは、日本語の文字と日本語の文字の間だけ
    for atom in re.split(r"(?<=[^\x00-\x7f])(?=[^\x00-\x7f])", title):
        if chunks[-1] and len((chunks[-1] + atom).encode("utf-8")) > 45:
            chunks.append("")
        chunks[-1] += atom
    return " ".join(f"=?utf-8?b?{base64.b64encode(c.encode('utf-8')).decode('ascii')}?=" for c in chunks)


def table_html(text: str) -> str:
    rows = [line.split("|") for line in text.split("\n") if "|" in line]
    cell = 'style="border:1px solid #999;padding:4px 8px"'
    body = "".join(
        "<tr>" + "".join(f"<{tag} {cell}>{html.escape(x, quote=False)}</{tag}>" for x in row) + "</tr>"
        for tag, row in (("th" if i == 0 else "td", r) for i, r in enumerate(rows)))
    notes = "".join(f"<p>{html.escape(line, quote=False)}</p>" for line in text.split("\n") if line.strip() and "|" not in line)
    return f'<table style="border-collapse:collapse">{body}</table>{notes}'


def figure_url(article: dict) -> str:
    return RAW + article["figure"]["file"]


def build_mail(article: dict, status: str) -> str:
    parts = []
    for key, heading in ORDER:
        parts.append(f"<h2>{html.escape(heading, quote=False)}</h2>")
        if key in ("group_table", "table"):
            parts.append(table_html(article["sections"][key]))
            continue
        lines = article["sections"][key].split("\n")
        for line in (x for x in lines if x.strip()):
            text = html.escape(line, quote=False)
            if key in ("sources", "references"):  # URL はリンクにする
                head, mark, url = text.partition("https://")
                if mark:
                    text = f'{head}<a href="https://{url}">https://{url}</a>'
            parts.append(f"<p>{text}</p>")
        if key == "results":  # 図は結果の下に置く
            note = article["sections"]["figure_note"]
            parts.append(f'<p><img src="{figure_url(article)}" alt="{html.escape(note)}" style="max-width:100%;height:auto"></p>')
            parts.append(f"<p>{html.escape(note, quote=False)}</p>")
    parts.append(f"<p>{html.escape(NOTE, quote=False)}</p>")
    return f"[status {status}]\n[category 教育データ分析]\n" + "\n".join(parts) + "\n[end]\n"


def preview(path: Path) -> int:
    """承認前の確認用。必ず下書きで送り、台帳に記録しない。承認以外の検査は通っていること。"""
    article = json.loads(path.read_text(encoding="utf-8"))
    errors = [e for name, check in gate.LAYERS[:-1] for e in check(article)]
    if errors:
        print("送りません:\n" + "\n".join(errors))
        return 1
    failed = warm([figure_url(article)])
    if failed:
        print(f"::error::図を読み込めません: {failed}")
        return 1
    send(subject_header(article["title"]), build_mail(article, "draft"))
    print(f"確認用の下書きを送りました: {path.name}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--preview", metavar="FILE", help="articles/ の1本を確認用の下書きで送る")
    args = parser.parse_args()
    if args.preview:
        return preview(ARTICLES / Path(args.preview).name)
    ledger = load_ledger()
    ready, stopped = candidates(list(ARTICLES.glob("*.json")), ledger)
    for name, errors in stopped.items():
        print(f"送らない {name}: {errors[0]}（ほか{len(errors) - 1}件）")
    if not ready:
        print("::warning::承認済みで未投稿の論文はありません。何も送りません")
        return 0
    path, article = ready[0]
    status = "publish" if os.environ.get("POST_STATUS") == "publish" else "draft"
    mail = build_mail(article, status)
    print(f"選んだ論文: {path.name}（{status}）")
    if args.dry_run:
        print(mail)
        return 0
    if warm([figure_url(article)]):
        print("::error::図を読み込めないので送りません")
        return 1
    send(subject_header(article["title"]), mail)
    ledger.append({"date": datetime.now(gate.JST).strftime("%Y-%m-%d"), "status": status, "file": path.name,
                   "dataset_id": article["dataset_id"], "sha256": article["approval"]["sha256"]})
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"送信して台帳に記録しました。残り {len(ready) - 1} 本")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
