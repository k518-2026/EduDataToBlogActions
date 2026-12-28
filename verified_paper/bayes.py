"""相関係数のベイズ分析。

事前分布は、-1〜1 に引き伸ばしたベータ分布 Beta(1/κ, 1/κ)。κ=1 は一様分布（JASP の初期設定と同じ）。
尤度は、r の正確な標本分布（Hotelling の式）。検算には別の式を使う（gate.py）。
"""
import numpy as np
from scipy import integrate, special

KAPPAS = (1 / 3, 1 / 2, 1.0, 1.5, 2.0)
MAIN = 1.0


def _likelihood_ratio(rho, r: float, n: int):
    """r の密度の比 f(r|ρ) / f(r|ρ=0)。"""
    return np.exp(0.5 * (n - 1) * np.log1p(-rho * rho) - (n - 1.5) * np.log1p(-rho * r)) * (
        special.hyp2f1(0.5, 0.5, n - 0.5, 0.5 * (1 + rho * r)) / special.hyp2f1(0.5, 0.5, n - 0.5, 0.5))


def _prior(rho, kappa: float):
    a = 1.0 / kappa
    return (1 - rho * rho) ** (a - 1) / (2 ** (2 * a - 1) * special.beta(a, a))


def _area(r, n, kappa, low, high):
    points = [r] if low < r < high else None
    return integrate.quad(lambda x: _likelihood_ratio(x, r, n) * _prior(x, kappa), low, high,
                          points=points, limit=200)[0]


def analyze(r: float, n: int, kappa: float = MAIN) -> dict:
    """BF10（両側）、BF-0（負の相関という片側の仮説）、事後分布の中央値と95%信用区間。"""
    bf10 = _area(r, n, kappa, -1, 1)
    bf_neg = 2 * _area(r, n, kappa, -1, 0)
    grid = np.linspace(-1, 1, 200001)[1:-1]
    weight = _likelihood_ratio(grid, r, n) * _prior(grid, kappa)
    cdf = np.cumsum(weight)
    cdf /= cdf[-1]
    low, median, high = (float(np.interp(q, cdf, grid)) for q in (0.025, 0.5, 0.975))
    return {"bf10": float(bf10), "bf_neg": float(bf_neg), "median": median, "low": low, "high": high}


def robustness(r: float, n: int) -> list:
    return [(k, analyze(r, n, k)) for k in KAPPAS]
