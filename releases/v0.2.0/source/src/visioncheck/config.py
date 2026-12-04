"""全局配置：标准字段、列名识别、校验阈值、数据结构。

所有可调阈值集中在本文件，便于按地区口径调整。
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

APP_NAME = "视力数据体检助手"
APP_VERSION = "V3.0"
APP_TITLE = f"{APP_NAME} {APP_VERSION}"
REPORT_PREFIX = "【检测报告】"


class Level(str, Enum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


COLUMN_TITLES: dict[Level, str] = {
    Level.P0: "P0_格式错误",
    Level.P1: "P1_逻辑可疑",
    Level.P2: "P2_同比异常",
    Level.P3: "P3_批量雷同",
}

LEVEL_COLOR: dict[Level, str] = {
    Level.P0: "FFF2CCCC",  # 浅红
    Level.P1: "FFFFF2CC",  # 浅黄
    Level.P2: "FFFFF2CC",
    Level.P3: "FFFFF2CC",
}

# ---------------------------------------------------------------- 标准字段
F_ID = "学籍号"
F_NAME = "姓名"
F_GENDER = "性别"
F_BIRTH = "出生日期"
F_CLASS = "年级班级"
F_LVA = "左眼裸眼视力"
F_RVA = "右眼裸眼视力"
F_LS = "左眼球镜S"
F_LC = "左眼柱镜C"
F_LA = "左眼轴位A"
F_RS = "右眼球镜S"
F_RC = "右眼柱镜C"
F_RA = "右眼轴位A"
F_OK = "OK镜"

VA_FIELDS: tuple[str, ...] = (F_LVA, F_RVA)
SPH_FIELDS: tuple[str, ...] = (F_LS, F_RS)
CYL_FIELDS: tuple[str, ...] = (F_LC, F_RC)
AXIS_FIELDS: tuple[str, ...] = (F_LA, F_RA)
REFRACTION_FIELDS: tuple[str, ...] = (F_LS, F_LC, F_LA, F_RS, F_RC, F_RA)

SIDE_LABEL: dict[str, str] = {
    F_LVA: "左眼", F_RVA: "右眼",
    F_LS: "左眼", F_LC: "左眼", F_LA: "左眼",
    F_RS: "右眼", F_RC: "右眼", F_RA: "右眼",
}

# ---------------------------------------------------------------- 阈值
VA_MIN = 3.0            # 裸眼视力有效下限
VA_MAX = 5.3            # 裸眼视力有效上限
VA_UNDETECTED = 9.0     # 无法检测的代码值
VA_DECIMALS = 1         # 视力最多 1 位小数

SPH_MIN, SPH_MAX = -20.0, 20.0
CYL_MIN, CYL_MAX = -20.0, 20.0
AXIS_MIN, AXIS_MAX = 0, 180
REFRACTION_DECIMALS = 2

P1_HIGH_MYOPIA_S = -6.00        # 高度近视球镜阈值
P1_HIGH_MYOPIA_VA = 4.5         # 若视力仍 ≥ 4.5 则矛盾
P1_HIGH_HYPEROPIA_S = 3.00      # 高度远视球镜阈值
P1_HIGH_HYPEROPIA_VA = 4.8
P1_LOW_VA = 4.0                 # 极差视力阈值
P1_NORMAL_REFRACTION = 0.50     # |S|、|C| 均 ≤ 0.50 视为屈光正常
P1_ASTIG_AXIS = 0.50            # |C| ≥ 0.50 时轴位不得为 0
P3_MIN_RUN = 5                  # 连续雷同最小行数

P2_VA_DROP = 0.40               # 视力下降 ≥ 0.4
P2_MYOPIA_GAIN = 1.50           # 球镜增加 ≥ 1.50D（更负）
P2_ASTIG_GAIN = 1.00            # 散光增加 ≥ 1.00D
P2_REVERSE_HIST_S = -3.00       # 上期重度近视
P2_REVERSE_CUR_S = -0.50        # 本期恢复正常

# ---------------------------------------------------------------- 数据结构
@dataclass
class Issue:
    """单条检测问题。"""
    row: int                        # DataFrame 位置索引
    level: Level
    rule: str                       # 规则短码，如 P0-VA-RANGE
    message: str
    fields: tuple[str, ...] = ()    # 涉及的标准字段，用于单元格着色


@dataclass
class LoadedTable:
    """已解析的表格。"""
    path: Path
    sheet_name: str
    header_row: int                 # Excel 中表头行号（1-based）
    df: "object"                    # pandas.DataFrame，列名为标准字段，索引 0..n-1
    columns: dict[str, int]         # 标准字段 -> Excel 列号（1-based）
    excel_rows: list[int]           # df 索引 -> Excel 行号
    raw_headers: list[str] = field(default_factory=list)

    @property
    def n_rows(self) -> int:
        return len(self.excel_rows)

    def excel_row_of(self, idx: int) -> int:
        return self.excel_rows[idx]


# ---------------------------------------------------------------- 列名识别
_LEFT_TOKENS = ("左", "os")
_RIGHT_TOKENS = ("右", "od")


def _compact(raw: object) -> str:
    s = unicodedata.normalize("NFKC", str(raw or "")).strip().lower()
    return re.sub(r"[\s\u3000]+", "", s)


def _side_of(text: str) -> str | None:
    if any(t in text for t in _LEFT_TOKENS):
        return "L"
    if any(t in text for t in _RIGHT_TOKENS):
        return "R"
    return None


def classify_column(raw: object) -> str | None:
    """把一个原始表头映射为标准字段名；无法识别时返回 None。"""
    c = _compact(raw)
    if not c or c in {"序号", "编号", "no", "no."}:
        return None
    if "学籍" in c or c in {"学号", "学籍号"}:
        return F_ID
    if "姓名" in c or c in {"名字", "学生"}:
        return F_NAME
    if "性别" in c:
        return F_GENDER
    if "出生" in c or "生日" in c:
        return F_BIRTH
    if "班级" in c or "年级" in c:
        return F_CLASS
    if "ok镜" in c or "角膜塑形" in c or "塑形镜" in c:
        return F_OK
    if "视力" in c:
        if "矫正" in c or "戴镜" in c:
            return None                      # 只取裸眼，忽略矫正视力列
        side = _side_of(c)
        if side == "L":
            return F_LVA
        if side == "R":
            return F_RVA
        return None
    # 屈光四联（球镜/柱镜/轴位），需按眼别拆分
    if "轴位" in c or "axis" in c or c.endswith(("a", "ax")):
        side = _side_of(c)
        return F_LA if side == "L" else F_RA if side == "R" else None
    if "柱镜" in c or "cyl" in c or c.endswith("c"):
        side = _side_of(c)
        return F_LC if side == "L" else F_RC if side == "R" else None
    if "球镜" in c or "sph" in c or c.endswith("s"):
        side = _side_of(c)
        return F_LS if side == "L" else F_RS if side == "R" else None
    return None


def map_columns(raw_headers: list[str]) -> dict[str, int]:
    """返回 标准字段 -> Excel 列号（1-based）。同字段多列时取最左一列。"""
    mapping: dict[str, int] = {}
    for idx, raw in enumerate(raw_headers, start=1):
        std = classify_column(raw)
        if std and std not in mapping:
            mapping[std] = idx
    return mapping
