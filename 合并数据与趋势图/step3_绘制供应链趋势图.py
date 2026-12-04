# -*- coding: utf-8 -*-
"""
step3 附：供应链稳定性与风险水平 · 年度趋势折线图
====================================================
数据来源：output\step3_合并数据_控制变量样本.dta（两边都匹配的 58,239 条观测）
处理：供应链风险水平做 1%/99% 缩尾（消除 2015 年极端值），再求年度均值
输出：output\供应链稳定性与风险_年度趋势图.png
"""

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

MAIN = r"D:\人工智能\output\step3_合并数据_控制变量样本.dta"
OUT = r"D:\人工智能\output\供应链稳定性与风险_年度趋势图.png"

# 读数据，只保留两边都成功匹配的观测（匹配状态==2）
df = pd.read_stata(MAIN, convert_categoricals=False)
df = df[df["匹配状态"] == 2]

# 供应链稳定性年度均值
g1 = df.dropna(subset=["供应链稳定性"]).groupby("year")["供应链稳定性"].mean()

# 供应链风险水平：先 1%/99% 缩尾，再求年度均值
r = df["供应链风险水平"].dropna()
tmp = df.dropna(subset=["供应链风险水平"]).copy()
tmp["风险缩尾"] = tmp["供应链风险水平"].clip(r.quantile(0.01), r.quantile(0.99))
g2 = tmp.groupby("year")["风险缩尾"].mean()

# 中文显示
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

fig, ax1 = plt.subplots(figsize=(12, 6.5), dpi=150)
x = g1.index

c1, c2 = "#185FA5", "#BA7517"
l1, = ax1.plot(x, g1.values, color=c1, marker="o", linewidth=2.4,
               markersize=5, label="供应链稳定性（左轴）")
ax1.set_xlabel("年份", fontsize=12)
ax1.set_ylabel("供应链稳定性均值", color=c1, fontsize=12)
ax1.tick_params(axis="y", labelcolor=c1)
ax1.set_ylim(0.4, 1.05)
ax1.grid(alpha=0.25, linestyle="--")
ax1.set_xticks(x)
ax1.set_xticklabels(x, rotation=45, ha="right", fontsize=9)

ax2 = ax1.twinx()
l2, = ax2.plot(x, g2.values, color=c2, marker="s", linewidth=2.4,
               linestyle="--", markersize=5, label="供应链风险水平（右轴，1%/99%缩尾）")
ax2.set_ylabel("供应链风险水平均值", color=c2, fontsize=12)
ax2.tick_params(axis="y", labelcolor=c2)
ax2.set_ylim(0.55, 0.9)

plt.title("上市公司供应链稳定性与风险水平 · 年度趋势（2002–2024）\n"
          "基于合并数据 58,239 条匹配观测；2002–2008 年样本较少，重点看 2009 年以后",
          fontsize=13)
plt.legend([l1, l2], [l.get_label() for l in [l1, l2]], loc="upper left", fontsize=10)
fig.tight_layout()
fig.savefig(OUT, bbox_inches="tight")
plt.close(fig)
print("已保存：", OUT)
