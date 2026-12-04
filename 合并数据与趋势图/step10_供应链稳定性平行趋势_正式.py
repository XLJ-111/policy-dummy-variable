# -*- coding: utf-8 -*-
r"""
============================================================================
第 10 步：跨境电商综试区对企业供应链稳定性的影响 · 平行趋势检验图（正式版）
============================================================================
这次用的是合并数据里【真实存在】的被解释变量：供应链稳定性（不再占位）。

如果你想换成别的真实变量，只改下面 OUTCOME / YLABEL / TITLE 三行即可，
数据里可选的被解释变量（都在 step4 数据里真实存在）：
    供应链核心：供应链稳定性、供应链风险水平、重复供应商数量、重复客户数量、
                生产量季度标准差、需求量季度标准差
    财务/治理：Size、Lev、ROA、ROE、TobinQ、Growth、Top1、SOE、Board、INST、Pay ...

方法（事件研究法，仿论文样式）：
    y_it = 企业FE + 年份FE + Σ βk·(Treat_i × 1[事件时间=k]) + ε_it
    - Treat = 企业所在城市是否为综试区城市
    - 事件时间 k = 当年 − 城市获批年份（对照组用虚拟获批年份 2020）
    - 基期 k = −1（系数归一为 0），窗口 −8 ~ +5
    - 标准误在企业层面聚类
    - 图上每个点 = βk + 95% 置信区间误差棒
    读图：政策前的点置信区间盖住 0 → 事前无差异 → 平行趋势成立
============================================================================
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS

# ---------------- 可修改区（换变量只改这里）----------------
OUTCOME = "供应链稳定性"     # 真实变量：供应链稳定性（0~1）
YLABEL = "政策效应（供应链稳定性）"
TITLE = "跨境电商综试区对企业供应链稳定性的影响"
PLACEBO_YEAR = 2020          # 对照组虚拟获批年份（处理组获批年份中位数）
WIN_MIN, WIN_MAX = -8, 5     # 事件窗口，仿论文图 -8 ~ +5
REF = -1                     # 基期
# ----------------------------------------------------------

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "output" / "step4_合并数据_含综试区.dta"
OUT_DIR = ROOT / "output"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False


def event_study(df, outcome):
    """事件研究法回归，返回每个相对年份的系数与 95% 置信区间。"""
    d = df.copy()
    # 只保留两边都匹配的观测（供应链变量才有值）
    d = d[d["匹配状态"] == 2]
    # 获批年份：处理组用真实获批年份，对照组用虚拟年份 2020
    d["获批"] = d["综试区获批年份"].fillna(PLACEBO_YEAR)
    d["et"] = (d["year"] - d["获批"]).clip(WIN_MIN, WIN_MAX)
    d = d.dropna(subset=[outcome])
    ks = [k for k in range(WIN_MIN, WIN_MAX + 1) if k != REF]
    for k in ks:
        d[f"D{k}"] = ((d["综试区城市"] == 1) & (d["et"] == k)).astype(float)
    # 面板设定：企业 + 年份
    reg = d.set_index(["stkcd", "year"])
    mod = PanelOLS(reg[outcome], reg[[f"D{k}" for k in ks]],
                   entity_effects=True, time_effects=True)
    res = mod.fit(cov_type="clustered", cluster_entity=True)
    coef = {}
    for k in ks:
        c = float(res.params[f"D{k}"]); se = float(res.std_errors[f"D{k}"])
        coef[k] = (round(c, 4), round(se, 4),
                   round(c - 1.96 * se, 4), round(c + 1.96 * se, 4))
    coef[REF] = (0.0, 0.0, 0.0, 0.0)   # 基期归一为 0
    return dict(sorted(coef.items())), int(res.nobs)


def plot(coef, nobs):
    """仿论文样式：系数点 + 95% 置信区间误差棒 + 0 基准线/竖虚线。"""
    ks = sorted(coef)
    est = np.array([coef[k][0] for k in ks])
    lo = np.array([coef[k][2] for k in ks])
    hi = np.array([coef[k][3] for k in ks])
    yerr = np.vstack([est - lo, hi - est])

    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    ax.axhline(0, color="#333333", linewidth=1.0, zorder=1)          # 0 水平基准线
    ax.axvline(-0.5, color="#333333", linewidth=1.0, linestyle="--", zorder=1)  # 政策时点

    BLUE = "#2C3E7B"
    ax.errorbar(ks, est, yerr=yerr, fmt="o-", color=BLUE, ecolor=BLUE,
                elinewidth=1.3, capsize=3, capthick=1.3, markersize=5,
                linewidth=1.6, zorder=3)

    # y 轴范围自适应（不依赖具体量纲）
    span = max(hi.max() - lo.min(), 0.01)
    pad = span * 0.18
    lim_lo, lim_hi = lo.min() - pad, hi.max() + pad
    ax.set_ylim(lim_lo, lim_hi)
    ax.set_xlim(WIN_MIN - 0.4, WIN_MAX + 0.4)
    ax.set_xticks(range(WIN_MIN, WIN_MAX + 1))
    ax.set_xlabel("政策前后（相对获批年份，基期 = −1）", fontsize=11)
    ax.set_ylabel(YLABEL, fontsize=11)
    ax.set_title(TITLE + "\n（真实数据：被解释变量 = 供应链稳定性）", fontsize=12)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.text(WIN_MIN, lim_hi - 0.03 * span, f"N = {nobs:,}", fontsize=9, color="#5F5E5A")
    fig.tight_layout()
    png = OUT_DIR / "step10_供应链稳定性平行趋势_正式.png"
    fig.savefig(png, bbox_inches="tight")
    plt.close(fig)
    return png


def main():
    df = pd.read_stata(DATA, convert_categoricals=False)
    print(f"读入 {len(df):,} 行")
    coef, nobs = event_study(df, OUTCOME)
    png = plot(coef, nobs)
    out = {"outcome": OUTCOME, "nobs": nobs,
           "coef": {str(k): v for k, v in coef.items()}}
    with open(OUT_DIR / "step10_供应链稳定性平行趋势系数.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(f"保存：{png}")
    print(f"被解释变量：{OUTCOME}   样本量 N = {nobs:,}")
    for k in sorted(coef):
        c, se, lo, hi = coef[k]
        sig = "显著" if (lo > 0 or hi < 0) else "不显著"
        print(f"  k={k:>3}: 系数={c:>8.4f}  95%CI=[{lo:.4f}, {hi:.4f}]  {sig}")


if __name__ == "__main__":
    main()
