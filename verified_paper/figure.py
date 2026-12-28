"""散布図（3群の色分け、回帰直線と95%信用区間の帯）を作る。

帯は回帰直線の信用区間で、切片・傾き・誤差の大きさに情報のない事前分布（1/σ に比例）を置いた場合のもの。
このとき帯は、頻度論の平均の95%信頼区間と同じ形になる。相関係数の事前分布（Beta）とは別である。
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

from verified_paper.compose import GROUPS, SHORT, SUBJECTS, predictor, subset, thirds

HERE = Path(__file__).resolve().parent
FIGURES = HERE / "figures"
COLORS = ("#2563eb", "#16a34a", "#9333ea")


def points(doc: dict) -> dict:
    out = {"factor": doc["factor"], "log": doc["log"]}
    for subject in SUBJECTS:
        rows = subset(doc, subject)
        group = {r["国・地域"]: g for g, members in enumerate(thirds(doc, rows)) for r in members}
        out[subject] = [[r["国・地域"], r["指標値"], r[f"{subject}得点"], group[r["国・地域"]]] for r in rows]
    return out


def data_hash(doc: dict) -> str:
    return hashlib.sha256(json.dumps(points(doc), ensure_ascii=False).encode("utf-8")).hexdigest()


def band(x: list, y: list, grid: np.ndarray) -> tuple:
    """(直線, 下限, 上限)。"""
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    slope, intercept = np.polyfit(x, y, 1)
    s = np.sqrt(np.sum((y - intercept - slope * x) ** 2) / (n - 2))
    half = stats.t.ppf(0.975, n - 2) * s * np.sqrt(1 / n + (grid - x.mean()) ** 2 / np.sum((x - x.mean()) ** 2))
    line = intercept + slope * grid
    return line, line - half, line + half


def render(doc: dict, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import rcParams
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

    rcParams["font.family"] = ["Yu Gothic", "Meiryo"]
    rcParams["axes.unicode_minus"] = False
    data = points(doc)
    name = SHORT[doc["factor"]]
    axis_label = {"gdp": f"{name}（国際ドル、対数目盛）", "escs": f"{name}（指標）", "history": f"{name}（年）",
                  "escslink": f"{name}（ESCSで説明される割合、%）", "inclusion": f"{name}（0～100）", "escsvar": f"{name}（ESCSの分散）"}[doc["factor"]]
    fig, axes = plt.subplots(3, 1, figsize=(8.4, 15), dpi=150)
    for ax, letter, subject in zip(axes, "ABC", SUBJECTS):
        items = data[subject]
        x = [predictor(doc, v) for _, v, _, _ in items]
        y = [s for _, _, s, _ in items]
        grid = np.linspace(min(x), max(x), 200)
        line, low, high = band(x, y, grid)
        ax.fill_between(grid, low, high, color="#f2a65a", alpha=0.35, label="回帰直線の95%信用区間")
        ax.plot(grid, line, color="#c2410c", linewidth=2, label="回帰直線")
        for g, group in enumerate(GROUPS):
            ax.scatter([a for a, i in zip(x, items) if i[3] == g], [i[2] for i in items if i[3] == g],
                       s=26, color=COLORS[g], alpha=0.8, label=group)
        for j, item in enumerate(items):
            if item[0] == "日本":
                ax.scatter([x[j]], [y[j]], s=90, color="#dc2626", marker="D", zorder=3, label="日本")
        if doc["log"]:
            ticks = [t for t in (3000, 5000, 10000, 20000, 50000, 100000) if min(x) <= np.log10(t) <= max(x)]
            ax.xaxis.set_major_locator(FixedLocator(np.log10(ticks)))
            ax.xaxis.set_minor_locator(NullLocator())
            ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{10 ** v:,.0f}"))
        ax.set_title(f"{letter}　{subject}　n={len(items)}国・地域", loc="left", fontsize=13)
        ax.set_xlabel(axis_label)
        ax.set_ylabel(f"{subject}の平均得点（点）")
        ax.grid(alpha=0.25)
    axes[0].legend(fontsize=9, loc="best")
    fig.suptitle(f"{name}とPISA 2025の平均得点", fontsize=14)
    fig.tight_layout()
    path.parent.mkdir(exist_ok=True)
    fig.savefig(path, metadata={"Software": None})
    plt.close(fig)


def build(dataset_id: str, doc: dict) -> dict:
    """図を作り、論文に書き込む記録を返す。"""
    digest = data_hash(doc)
    path = FIGURES / f"{dataset_id}-{digest[:8]}.png"
    render(doc, path)
    return {"file": f"figures/{path.name}", "data": digest, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def check(figure: dict, doc: dict) -> list:
    if not figure:
        return ["図がありません"]
    path = HERE / figure.get("file", "")
    if figure.get("data") != data_hash(doc):
        return ["図が今のデータから作られていません"]
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != figure.get("sha256"):
        return ["図のファイルが記録と違います"]
    return []
