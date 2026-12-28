"""散布図（回帰直線と95%信用区間の帯）を作る。

帯は回帰直線の信用区間で、切片・傾き・誤差の大きさに情報のない事前分布（1/σ に比例）を置いた場合のもの。
このとき帯は、頻度論の平均の95%信頼区間と同じ形になる。相関係数の事前分布（Beta）とは別である。
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
FIGURES = HERE / "figures"


def points(doc: dict) -> dict:
    subject = doc.get("subject", "数学")
    rows = doc["data"]
    return {"subject": subject, "names": [r["国・地域"] for r in rows],
            "x": [r[f"{subject}得点"] for r in rows], "y": [r["男女得点差"] for r in rows]}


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

    rcParams["font.family"] = ["Yu Gothic", "Meiryo"]
    rcParams["axes.unicode_minus"] = False
    data = points(doc)
    subject, names, x, y = data["subject"], data["names"], data["x"], data["y"]
    grid = np.linspace(min(x), max(x), 200)
    fig, axes = plt.subplots(2, 1, figsize=(8.4, 11), dpi=150)
    panels = ((axes[0], y, f"A　男女差（男子－女子）", "男子－女子（点）"),
              (axes[1], [abs(v) for v in y], "B　差の大きさ（絶対値）", "差の大きさ（点）"))
    for ax, values, title, label in panels:
        line, low, high = band(x, values, grid)
        ax.fill_between(grid, low, high, color="#f2a65a", alpha=0.35, label="回帰直線の95%信用区間")
        ax.plot(grid, line, color="#c2410c", linewidth=2, label="回帰直線")
        ax.scatter(x, values, s=26, color="#2563eb", alpha=0.8, label="国・地域")
        i = names.index("日本")
        ax.scatter([x[i]], [values[i]], s=90, color="#dc2626", marker="D", zorder=3, label="日本")
        ax.axhline(0, color="#555555", linewidth=0.8, linestyle="--")
        ax.set_title(f"{title}　n={len(x)}国・地域", loc="left", fontsize=13)
        ax.set_xlabel(f"{subject}の平均得点")
        ax.set_ylabel(label)
        ax.grid(alpha=0.25)
    axes[0].legend(fontsize=9, loc="best")
    fig.suptitle(f"{subject}の平均得点と男女差（PISA 2025）", fontsize=14)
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
