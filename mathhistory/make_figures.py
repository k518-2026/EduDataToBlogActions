"""figures/*.tex を PNG にする。LuaLaTeX と pdftoppm が要る（手元の PC で実行する）。

  python mathhistory/make_figures.py            PNG が無いか古い図だけ
  python mathhistory/make_figures.py 名前 ...   指定した図を作り直す
"""
import subprocess
import sys
import tempfile
from pathlib import Path

FIGURES = Path(__file__).resolve().parent / "figures"


def main(names: list[str]) -> int:
    sources = [FIGURES / f"{n}.tex" for n in names] or sorted(
        t for t in FIGURES.glob("*.tex")
        if not t.with_suffix(".png").exists() or t.with_suffix(".png").stat().st_mtime < t.stat().st_mtime
    )
    failed = []
    with tempfile.TemporaryDirectory() as work:
        for source in sources:
            run = subprocess.run(
                ["lualatex", "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={work}", source.name],
                cwd=FIGURES, capture_output=True, text=True, errors="replace",
            )
            if run.returncode:
                failed.append(source.stem)
                print("FAIL", source.stem, run.stdout[run.stdout.find("\n!"):][:400])
                continue
            subprocess.run(["pdftoppm", "-png", "-r", "130", "-singlefile",
                            str(Path(work) / f"{source.stem}.pdf"), str(source.with_suffix(""))], check=True)
    print(f"{len(sources) - len(failed)} 枚作成、失敗 {len(failed)} 枚")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
