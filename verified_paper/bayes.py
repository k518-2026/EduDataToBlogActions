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


# ---- 3群の平均の差（一元配置分散分析）のベイズファクター ----
# Rouder ら (2012) の方法。群の効果（標準化）に尺度 rscale の多変量コーシー事前分布を置く（JASP の初期設定は 0.5）。

RSCALES = (0.25, 0.5, 0.707, 1.0)
RSCALE_MAIN = 0.5


def anova_bf(groups: list, rscale: float = RSCALE_MAIN) -> float:
    """BF10（群の平均が違う／違わない）。"""
    y = np.concatenate([np.asarray(g, float) for g in groups])
    n, a = len(y), len(groups)
    member = np.repeat(np.arange(a), [len(g) for g in groups])
    # 合計が 0 になる効果の、直交する基底
    basis = np.linalg.svd(np.eye(a) - 1.0 / a)[0][:, : a - 1]
    x = basis[member]
    x = x - x.mean(axis=0)
    y = y - y.mean()
    xx, xy, yy = x.T @ x, x.T @ y, float(y @ y)

    def integrand(t):
        g = np.exp(t)
        m = np.eye(a - 1) / g + xx
        sse = yy - xy @ np.linalg.solve(m, xy)
        log_bf = -0.5 * np.linalg.slogdet(np.eye(a - 1) + g * xx)[1] - 0.5 * (n - 1) * np.log(sse / yy)
        # g の事前分布は逆ガンマ(1/2, rscale^2/2)。t=log g の密度
        log_prior = 0.5 * np.log(rscale ** 2 / (2 * np.pi)) - 0.5 * t - rscale ** 2 / (2 * g)
        return np.exp(log_bf + log_prior)

    return float(integrate.quad(integrand, -15, 30, limit=400)[0])
