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

from mathhistory.post import send
from verified_paper import gate

HERE = Path(__file__).resolve().parent
ARTICLES = HERE / "articles"
LEDGER = HERE / "posted.json"
ORDER = (("abstract", "要約"), ("background", "背景"), ("prior", "これまでの研究"), ("novelty", "本研究の新規性（What's New）"),
         ("methodology", "方法"), ("results", "結果"), ("bayes", "ベイズ統計の結果"), ("comparison", "先行研究との比較"),
         ("discussion", "考察"), ("limitations", "この分析で分からないことと今後の課題"), ("sources", "データの取得元"),
         ("references", "引用文献"))
NOTE = ("この記事の数値・結果・先行研究との比較の文は、公表データと文献の記録からプログラムで組み立てた。"
        "背景と考察はAIが下書きし、投稿前に人が読んで承認した。")


def load_ledger() -> list:
    return json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else []


def candidates(paths: list, ledger: list) -> tuple:
    """(送ってよい論文, 止めた理由)。台帳にあるデータは二度送らない。"""
    done = {e["dataset_id"] for e in ledger}
    ready, stopped = [], {}
    for path in sorted(paths):
        article = json.loads(path.read_text(encoding="utf-8"))
        if article["dataset_id"] in done:
            continue
        errors = [f"{layer}: {e}" for layer, found in gate.run(article).items() for e in found]
        if errors:
            stopped[path.name] = errors
        else:
            ready.append((path, article))
    return ready, stopped


def subject_header(title: str) -> str:
    """件名を、英数字の並びの途中で区切らずに符号化する。

    WordPress は、英数字の途中で分かれた件名に空白を入れる（「PISA 2 025」になった実例がある）。
    """
    chunks = [""]
    for atom in re.findall(r"[\x00-\x7f]+|[^\x00-\x7f]", title):
        if chunks[-1] and len((chunks[-1] + atom).encode("utf-8")) > 45:
            chunks.append("")
        chunks[-1] += atom
    return " ".join(f"=?utf-8?b?{base64.b64encode(c.encode('utf-8')).decode('ascii')}?=" for c in chunks)


def build_mail(article: dict, status: str) -> str:
    parts = []
    for key, heading in ORDER:
        parts.append(f"<h2>{html.escape(heading, quote=False)}</h2>")
        lines = article["sections"][key].split("\n")
        for line in (x for x in lines if x.strip()):
            text = html.escape(line, quote=False)
            if key in ("sources", "references"):  # URL はリンクにする
                head, mark, url = text.partition("https://")
                if mark:
                    text = f'{head}<a href="https://{url}">https://{url}</a>'
            parts.append(f"<p>{text}</p>")
    parts.append(f"<p>{html.escape(NOTE, quote=False)}</p>")
    return f"[status {status}]\n[category 教育データ分析]\n" + "\n".join(parts) + "\n[end]\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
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
    send(subject_header(article["title"]), mail)
    ledger.append({"date": datetime.now(gate.JST).strftime("%Y-%m-%d"), "status": status, "file": path.name,
                   "dataset_id": article["dataset_id"], "sha256": article["approval"]["sha256"]})
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"送信して台帳に記録しました。残り {len(ready) - 1} 本")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
