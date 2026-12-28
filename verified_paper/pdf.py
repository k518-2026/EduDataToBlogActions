"""論文の形の PDF と、査読レポートの PDF を作る（手元の LuaLaTeX を使う。公開はしない）。

    python -m verified_paper.factcheck            先に照合して verification.json を作る
    python -m verified_paper.pdf [論文.json ...]   指定がなければ全部

出力は verified_paper/pdf/ 。照合したあとで中身が変わった論文や、食い違いがある論文は作らない。
査読レポートは自動の検査と AI の確認をまとめたもので、人の査読ではない。表紙にそう書く。
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from verified_paper import compose, gate

HERE = Path(__file__).resolve().parent
OUT = HERE / "pdf"
SPECIAL = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#", "%": r"\%",
           "_": r"\_", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}", "²": r"\textsuperscript{2}",
           "ρ": r"$\rho$", "κ": r"$\kappa$", "η": r"$\eta$", "～": "〜"}
PREAMBLE = r"""\documentclass[a4paper,10pt]{ltjsarticle}
\usepackage{graphicx,array,tabularx,xurl}
\usepackage[margin=22mm]{geometry}
\setlength{\parindent}{1\zw}
\renewcommand{\arraystretch}{1.25}
\begin{document}
"""


def tex(text: str) -> str:
    return "".join(SPECIAL.get(c, c) for c in text)


def paragraphs(text: str) -> str:
    return "\n\n".join(tex(line) for line in text.split("\n") if line.strip())


def table(text: str) -> str:
    rows = [line.split("|") for line in text.split("\n") if "|" in line]
    columns = len(rows[0])
    spec = "|" + "l|" + ">{\\raggedright\\arraybackslash}X|" * (columns - 1)
    body = "\n".join(" & ".join(tex(c) for c in row) + r" \\ \hline" for row in rows)
    notes = "\n\n".join(tex(line) for line in text.split("\n") if line.strip() and "|" not in line)
    return (f"\\par\\medskip\\noindent\\footnotesize\\begin{{tabularx}}{{\\linewidth}}{{{spec}}}\\hline\n{body}\n"
            f"\\end{{tabularx}}\\par\\medskip\n{notes}\\par\\normalsize\n")


def references(text: str) -> str:
    items = []
    for line in (x for x in text.split("\n") if x.strip()):
        head, mark, url = line.partition("https://")
        items.append(r"\item " + tex(head) + (f"\\url{{https://{url}}}" if mark else ""))
    return "\\begin{itemize}\n" + "\n".join(items) + "\n\\end{itemize}\n"


def paper_tex(article: dict) -> str:
    s = article["sections"]
    parts = [PREAMBLE,
             f"\\begin{{center}}\\Large\\bfseries {tex(article['title'])}\\end{{center}}",
             r"\begin{center}\small 教育データ分析（未公刊の原稿。査読を経た学術誌の論文ではない）\end{center}",
             r"\subsection*{要約}", paragraphs(s["abstract"]),
             r"\section{はじめに}", paragraphs(s["background"]),
             r"\subsection{これまでの研究}", paragraphs(s["prior"]),
             r"\subsection{本研究の新規性（What's New）}", paragraphs(s["novelty"]),
             r"\section{方法}", paragraphs(s["methodology"]),
             r"\section{結果}", paragraphs(s["results"]),
             r"\begin{figure}[p]\centering",
             r"\includegraphics[width=\linewidth,height=0.86\textheight,keepaspectratio]{figure.png}",
             f"\\par\\small {tex(s['figure_note'])}\\end{{figure}}",
             r"\subsection{3群の平均得点}", table(s["group_table"]),
             r"\subsection{ベイズ統計の結果}", paragraphs(s["bayes"]),
             r"\subsection{頻度論とベイズ統計の比較}", table(s["table"]),
             r"\section{考察}", paragraphs(s["discussion"]),
             r"\subsection{先行研究との比較}", paragraphs(s["comparison"]),
             r"\section{この分析で分からないことと今後の課題}", paragraphs(s["limitations"]),
             r"\section*{データの取得元}", references(s["sources"]),
             r"\section*{引用文献}", references(s["references"]),
             r"\section*{作り方について}",
             "数値・結果・先行研究との比較の文は、公表データと文献の記録からプログラムで組み立てた。背景と考察はAIが下書きした。",
             r"\end{document}"]
    return "\n\n".join(parts)


def report_tex(name: str, article: dict, checked: dict, notes: dict) -> str:
    layers = [(label, check(article)) for label, check in gate.LAYERS]
    layer_rows = "\n".join(f"{tex(label)} & {'合格' if not errors else tex('不合格：' + '、'.join(errors))} \\\\ \\hline"
                           for label, errors in layers)
    review = article.get("review") or {"reviewer": "なし", "sentences": []}
    sentence_rows = "".join(f"\\item {tex(v['sentence'])}\\\\ 判定：{'支えられる' if v['supported'] else '支えられない'}"
                            + (f"（{tex(v['reason'])}）" if v.get("reason") else "") + "\n" for v in review["sentences"])
    bullets = lambda items: "\\begin{itemize}\n" + "\n".join(r"\item " + tex(i) for i in items) + "\n\\end{itemize}"
    parts = [PREAMBLE,
             r"\begin{center}\Large\bfseries 査読レポート\end{center}",
             r"\noindent\fbox{\parbox{0.97\linewidth}{これは自動の検査と AI による確認をまとめたもので、\textbf{人の研究者による査読ではない}。}}",
             f"\\par\\medskip\\noindent 対象：{tex(article['title'])}（{tex(name)}）\\\\ 照合した日：{checked['date']}\\\\ 中身の指紋：\\texttt{{{checked['content'][:16]}}}",
             r"\section{数値の照合}",
             f"論文づくりのコードとは別の読み取りで原本を読み直し、{checked['checked']}項目を照合した。食い違いは{len(checked['problems'])}件だった。"
             + ("3群の比較のベイズファクターは、R の BayesFactor（anovaBF）とも照合した。" if checked["r_checked"] else "R との照合はしていない。"),
             r"\section{6層の検査}",
             f"\\noindent\\begin{{tabularx}}{{\\linewidth}}{{|l|X|}}\\hline\n{layer_rows}\n\\end{{tabularx}}",
             r"\section{先行研究の確認}", tex(notes["literature"]["method"]),
             r"\section{査読の所見}", r"\subsection{すべての論文に共通する点}", bullets(notes["common"]),
             r"\subsection{この論文についての点}", bullets(notes["papers"].get(name, ["個別の所見はまだ書いていない。"])),
             r"\section{文章の節の1文ごとの確認}",
             f"確認役：{tex(review['reviewer'])}（書き手とは別の言語モデル）。",
             "\\begin{enumerate}\n" + sentence_rows + "\\end{enumerate}",
             r"\end{document}"]
    return "\n\n".join(parts)


def compile_pdf(source: str, target: Path, figure: Path = None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "doc.tex").write_text(source, encoding="utf-8")
        if figure:
            shutil.copy(figure, work / "figure.png")
        for _ in range(2):
            done = subprocess.run(["lualatex", "-interaction=nonstopmode", "-halt-on-error", "doc.tex"], cwd=work,
                                  capture_output=True, timeout=600)
            if done.returncode:
                log = (work / "doc.log").read_text(encoding="utf-8", errors="replace")
                raise RuntimeError(f"LaTeX が失敗しました: {target.name}\n{log[-2000:]}")
        missing = [x for x in (work / "doc.log").read_text(encoding="utf-8", errors="replace").splitlines()
                   if x.startswith("Missing character")]
        if missing:
            raise RuntimeError(f"出力されない文字があります: {target.name}\n" + "\n".join(missing[:5]))
        target.parent.mkdir(exist_ok=True)
        shutil.copy(work / "doc.pdf", target)


def main(targets: list) -> int:
    verification = json.loads((HERE / "verification.json").read_text(encoding="utf-8"))
    notes = json.loads((HERE / "review_notes.json").read_text(encoding="utf-8"))
    paths = [HERE / "articles" / Path(t).name for t in targets] or sorted((HERE / "articles").glob("*.json"))
    failed = 0
    for path in paths:
        article = json.loads(path.read_text(encoding="utf-8"))
        checked = verification.get(path.name)
        if not checked or checked["content"] != gate.content_hash(article) or checked["problems"]:
            print(f"作らない {path.name}: 今の中身を照合していないか、食い違いがあります（python -m verified_paper.factcheck）")
            failed += 1
            continue
        compile_pdf(paper_tex(article), OUT / f"{path.stem}_paper.pdf", HERE / article["figure"]["file"])
        compile_pdf(report_tex(path.name, article, checked, notes), OUT / f"{path.stem}_review.pdf")
        print(f"作りました {path.stem}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
