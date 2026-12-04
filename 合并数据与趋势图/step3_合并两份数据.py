# -*- coding: utf-8 -*-
r"""
============================================================================
第 3 步：把「供应链稳定性/风险」与「控制变量」两份数据按 代码 + 年份 合并
============================================================================

这个脚本解决的问题
-------------------
你有两份"上市公司—年份"层面的面板数据：

  A 表（供应链指标，Excel）：
      行业、地区、重复供应商/客户数量、供应链稳定性、供应链风险水平……
      —— 72,004 行，2002-2025 年，5,719 家公司（含金融、含 ST）

  B 表（控制变量，Stata .dta）：
      Size、Lev、ROA、TobinQ、SOE、董事会、股权结构……
      —— 59,241 行，2001-2024 年，5,271 家公司（已剔除金融、ST/PT，并缩尾）

两份数据各说各话，没法直接跑回归。合并的目的，是让每一行
"某公司某年"同时拥有【供应链指标】和【控制变量】。

为什么用「代码 + 年份」当合并键
-------------------------------
单独用"代码"不行：一家公司横跨很多年，会一对多匹配，行数爆炸。
单独用"年份"更不行：同一年有成千上万家公司。
只有"代码 + 年份"这个组合，才能唯一锁定"某公司某年"这一条观测。
专业说法：这是一个 1:1 的面板 merge（一个公司一年只有一行）。

合并方式怎么选（脚本顶部 MERGE_MODE 一处切换）
------------------------------------------------
  left_on_control（默认，推荐）：
      以【控制变量样本】为基准（左边），把供应链指标贴上去。
      保留全部 59,241 行控制变量观测；其中 58,239 行成功匹配到供应链数据，
      1,002 行没匹配上（这些行的供应链列会是空值）。
      优点：控制变量表已经"剔除金融、剔除 ST/PT、缩尾"，是干净的回归样本，
            以它为基准不会把不该进样本的公司带回来。跑回归时再删掉空值即可。

  inner：只保留两边都有的 58,239 行，最干净，但会丢掉 1,002 条控制变量观测。

  outer：两份数据的全部行都保留（70,006 行），信息最全，但样本里会混入
         金融公司、ST 公司、2025 年等控制变量表里没有的观测。

  left_on_supply：以【供应链数据】为基准，保留全部 72,004 行。

运行方式
--------
在本文件夹（D:\人工智能\code）打开命令行：
    ..\.venv\Scripts\python.exe step3_合并两份数据.py
或者用系统 Python（需已装 pandas、openpyxl）：
    python step3_合并两份数据.py

输出（都在 D:\人工智能\output 文件夹）
--------------------------------------
    step3_合并数据_控制变量样本.xlsx   给 Excel / 人看
    step3_合并数据_控制变量样本.dta    给 Stata 直接跑回归
    step3_合并说明.txt                合并报告（匹配了多少、少了多少）
============================================================================
"""

import sys
from pathlib import Path

import pandas as pd


# ---------------------------------------------------------------------------
# 【可修改区 1】合并方式：改这一行就能换口径
# ---------------------------------------------------------------------------
MERGE_MODE = "left_on_control"   # 可选: left_on_control / inner / outer / left_on_supply

# ---------------------------------------------------------------------------
# 【可修改区 2】文件路径
# ---------------------------------------------------------------------------
# __file__ 是"本脚本自己的路径"。.parent 拿到所在文件夹(code)，
# 再 .parent 拿到上一级(D:\人工智能)。这样无论从哪个目录运行都能找到数据。
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

SUPPLY_XLSX = ROOT / "上市公司供应链、稳定水平数据（2002-2025年）" / "上市公司-供应链稳定性、风险水平（2002-2025年).xlsx"
CONTROL_DTA = ROOT / "上市公司 控制变量_剔除金融剔除ST或PT已缩尾.dta"

OUT_DIR = ROOT / "output"
OUT_DIR.mkdir(exist_ok=True)          # 输出文件夹不存在就自动创建

# 同名列的后缀：两份表都有"行业代码""省份"，合并后靠后缀区分来自哪一边
SUFFIX_CONTROL = "_控制变量"
SUFFIX_SUPPLY = "_供应链"


def read_supply() -> pd.DataFrame:
    """读入 A 表：供应链指标 Excel，并做基础清洗。"""
    # read_excel 默认把第一行当表头。sheet_name=0 表示第一个工作表。
    df = pd.read_excel(SUPPLY_XLSX, sheet_name=0)

    # Excel 最后一列叫 'Unnamed: 18'，内容只有一个水印"马 克 数 据 网"，
    # 对分析没有任何用处，删掉。用 startswith 而不是写死列名，更稳妥。
    junk = [c for c in df.columns if str(c).startswith("Unnamed")]
    if junk:
        df = df.drop(columns=junk)

    # 关键一步：统一合并键的名字和类型。
    # Excel 里叫"股票代码"和"年份"，控制变量里叫 stkcd 和 year。
    # 名字不一样就拼不到一起，所以这里统一改名成 stkcd / year。
    # pd.to_numeric 防止代码列里混进文本（比如 "000001"）导致类型对不上。
    df["stkcd"] = pd.to_numeric(df["股票代码"], errors="coerce").astype("int64")
    df["year"] = pd.to_numeric(df["年份"], errors="coerce").astype("int64")

    # Excel 读进来时 "000001" 会丢掉前导零变成 1，这里补回 6 位字符串，
    # 方便你肉眼核对证券代码（不影响合并，合并用的是上面的整数 stkcd）。
    df["股票代码"] = df["stkcd"].astype(str).str.zfill(6)

    return df


def read_control() -> pd.DataFrame:
    """读入 B 表：控制变量 .dta，并做基础清洗。"""
    # convert_categoricals=False 很重要：
    # Stata 里 1=国有/0=非国有 这种"值标签"如果转成文字，后面就没法当数字算。
    df = pd.read_stata(CONTROL_DTA, convert_categoricals=False)

    # .dta 里有一列"知行数据分析"，内容是淘宝广告，恒定的一行字，没有信息量，删掉。
    if "知行数据分析" in df.columns:
        df = df.drop(columns=["知行数据分析"])

    # 同样统一合并键的名字和类型
    df["stkcd"] = pd.to_numeric(df["stkcd"], errors="coerce").astype("int64")
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("int64")

    return df


def check_keys(df: pd.DataFrame, name: str) -> None:
    """合并前的体检：键不能有缺失、不能有重复。否则合并结果会莫名其妙变多。"""
    n_missing = df[["stkcd", "year"]].isna().any(axis=1).sum()
    if n_missing:
        print(f"  [警告] {name} 有 {n_missing} 行代码或年份为空，将忽略这些行")
        df = df.dropna(subset=["stkcd", "year"])

    n_dup = df.duplicated(subset=["stkcd", "year"]).sum()
    if n_dup:
        print(f"  [警告] {name} 有 {n_dup} 行 '代码+年份' 重复，合并会变成一对多！")
        print("         重复示例：")
        print(df[df.duplicated(subset=["stkcd", "year"], keep=False)]
              .sort_values(["stkcd", "year"])
              .head(8)[["stkcd", "year"]]
              .to_string(index=False))
    else:
        print(f"  [OK] {name}：{len(df):,} 行，'代码+年份' 无重复 ✓")


def make_merge(control: pd.DataFrame, supply: pd.DataFrame) -> pd.DataFrame:
    """按 stkcd + year 合并两张表，并加一列中文的匹配状态。"""
    # 根据 MERGE_MODE 决定谁在左边（基准）、怎么合并
    if MERGE_MODE == "left_on_control":
        left, right, how = control, supply, "left"
    elif MERGE_MODE == "left_on_supply":
        left, right, how = supply, control, "left"
    elif MERGE_MODE == "inner":
        left, right, how = control, supply, "inner"
    elif MERGE_MODE == "outer":
        left, right, how = control, supply, "outer"
    else:
        raise ValueError(f"未知的 MERGE_MODE: {MERGE_MODE}")

    print(f"\n  合并方式：{MERGE_MODE}  (pandas how='{how}')")
    print(f"  左表 {len(left):,} 行  +  右表 {len(right):,} 行")

    # ---- 核心就这一行 ----
    # on=["stkcd","year"]：用这两列当"接头暗号"
    # how=...：左连接/内连接/外连接
    # suffixes：两边同名列自动加后缀，避免列名冲突
    # indicator=True：额外生成 _merge 列，标记每行是"两边都有"还是"只有一边"
    # validate="one_to_one"：强制检查键唯一，若有重复会直接报错而不是悄悄出错
    merged = pd.merge(
        left, right,
        on=["stkcd", "year"],
        how=how,
        suffixes=(SUFFIX_CONTROL, SUFFIX_SUPPLY),
        indicator=True,
        validate="one_to_one",
    )

    # 把 Stata 风格的 _merge 翻译成中文，方便筛选
    status_map = {
        "both": "两边都匹配",
        "left_only": "仅基准表有（另一边无数据）",
        "right_only": "仅另一边有（基准表无数据）",
    }
    merged["匹配状态"] = merged["_merge"].map(status_map)
    merged = merged.drop(columns=["_merge"])

    # 把最关键的识别列挪到最前面，打开表格一眼就能看到
    front = ["stkcd", "year", "证券代码", "股票代码", "id", "匹配状态"]
    front = [c for c in front if c in merged.columns]   # 某些模式下可能没有 id 等列
    merged = merged[front + [c for c in merged.columns if c not in front]]

    return merged


def main() -> None:
    print("=" * 70)
    print("第 3 步：合并 供应链指标 与 控制变量")
    print("=" * 70)

    # ---------- 1. 检查文件在不在 ----------
    for p in [SUPPLY_XLSX, CONTROL_DTA]:
        if not p.exists():
            print(f"[×] 找不到文件：{p}")
            sys.exit(1)

    # ---------- 2. 读入 ----------
    print("\n[1/4] 读入数据 ...")
    supply = read_supply()
    control = read_control()
    print(f"  供应链表：{len(supply):,} 行 × {supply.shape[1]} 列")
    print(f"  控制变量表：{len(control):,} 行 × {control.shape[1]} 列")

    # ---------- 3. 键的体检 ----------
    print("\n[2/4] 检查合并键（代码 + 年份）...")
    check_keys(control, "控制变量表")
    check_keys(supply, "供应链表")

    # ---------- 4. 合并 ----------
    print("\n[3/4] 执行合并 ...")
    merged = make_merge(control, supply)
    print(f"  合并结果：{len(merged):,} 行 × {merged.shape[1]} 列")

    # 匹配情况统计
    stat = merged["匹配状态"].value_counts()
    print("\n  匹配情况：")
    for k, v in stat.items():
        print(f"    {k}: {v:,} 行")

    # ---------- 5. 保存 ----------
    print("\n[4/4] 保存结果 ...")
    out_xlsx = OUT_DIR / "step3_合并数据_控制变量样本.xlsx"
    out_dta = OUT_DIR / "step3_合并数据_控制变量样本.dta"
    out_report = OUT_DIR / "step3_合并说明.txt"

    # index=False：不要把 pandas 的行号 0,1,2... 写进文件，那不是数据
    merged.to_excel(out_xlsx, index=False)
    # 中文列名 Stata 14+ 支持；version=118 兼容老版本 Stata
    merged.to_stata(out_dta, write_index=False, version=118)

    # 文本报告
    with open(out_report, "w", encoding="utf-8-sig") as f:
        f.write("两份数据合并说明\n")
        f.write("=" * 60 + "\n")
        f.write(f"合并方式：{MERGE_MODE}\n")
        f.write(f"合并键：stkcd（证券代码） + year（年份）\n")
        f.write(f"供应链表：{len(supply):,} 行 × {supply.shape[1]} 列，"
                f"年份 {int(supply['year'].min())}—{int(supply['year'].max())}\n")
        f.write(f"控制变量表：{len(control):,} 行 × {control.shape[1]} 列，"
                f"年份 {int(control['year'].min())}—{int(control['year'].max())}\n")
        f.write(f"合并结果：{len(merged):,} 行 × {merged.shape[1]} 列\n\n")
        f.write("匹配状态统计：\n")
        for k, v in stat.items():
            f.write(f"  {k}: {v:,} 行\n")
        f.write("\n核心变量非空情况：\n")
        for c in ["供应链稳定性", "供应链风险水平", "Size", "Lev", "ROA", "TobinQ"]:
            if c in merged.columns:
                f.write(f"  {c}: {int(merged[c].notna().sum()):,} 非空，"
                        f"{merged[c].notna().mean()*100:.1f}%\n")

    print(f"  [OK] Excel：{out_xlsx}")
    print(f"  [OK] Stata：{out_dta}")
    print(f"  [OK] 报告：{out_report}")
    print("\n完成。跑回归时记得按 '匹配状态' 删掉没匹配上的行，"
          "或对核心变量做 dropna()。")
    print("=" * 70)


if __name__ == "__main__":
    main()
