"""数据归一化：姓名、日期、性别、文本、数值。

原则：任何输入都不抛异常，无法解析一律返回 None，由调用方决定如何报错。
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata
from decimal import Decimal, InvalidOperation

from pypinyin import Style, lazy_pinyin

_EXCEL_EPOCH = dt.date(1899, 12, 30)
_DATE_PATTERN = re.compile(r"^(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})\s*日?$")
_COMPACT_DATE = re.compile(r"^(\d{4})(\d{2})(\d{2})(?:\d{2})?$")
_NAME_NOISE = re.compile(r"[（(][^）)]*[）)]")


def clean_text(value: object) -> str:
    """NFKC 规范化 + 去首尾空白；None/NaN 归一为空串。"""
    if value is None:
        return ""
    if isinstance(value, float) and value != value:  # NaN
        return ""
    s = unicodedata.normalize("NFKC", str(value))
    return s.replace("\u3000", " ").strip()


def name_key(value: object) -> str:
    """姓名转全拼：小写、无声调、去空格与括号备注。"""
    s = clean_text(value)
    if not s:
        return ""
    s = _NAME_NOISE.sub("", s)
    s = re.sub(r"\s+", "", s)
    if not s:
        return ""
    return "".join(lazy_pinyin(s, style=Style.NORMAL)).lower()


def normalize_date(value: object) -> str | None:
    """尽量解析为 YYYY-MM-DD；失败返回 None。

    支持 datetime/date、Excel 序列号、1990/1/2、1990-01-02、1990年1月2日、
    1990.1.2、19900102、带时间后缀的字符串。
    """
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        num = float(value)
        if num != num:  # NaN
            return None
        # 20000~80000 视为 Excel 日期序列号（1954~2119 年）
        if 20000 <= num <= 80000:
            try:
                return (_EXCEL_EPOCH + dt.timedelta(days=int(num))).isoformat()
            except (OverflowError, ValueError):
                return None
        text = str(int(num)) if num == int(num) else str(num)
        return _parse_date_text(text)
    return _parse_date_text(clean_text(value))


def _parse_date_text(text: str) -> str | None:
    s = text.strip()
    if not s:
        return None
    s = s.split("T")[0].split(" ")[0].strip()
    m = _DATE_PATTERN.match(s)
    if m:
        y, mo, d = (int(x) for x in m.groups())
        return _safe_date(y, mo, d)
    m = _COMPACT_DATE.match(s)
    if m:
        y, mo, d = (int(x) for x in m.groups())
        return _safe_date(y, mo, d)
    return None


def _safe_date(y: int, mo: int, d: int) -> str | None:
    try:
        return dt.date(y, mo, d).isoformat()
    except ValueError:
        return None


def normalize_gender(value: object) -> str | None:
    """归一为 M / F；无法识别返回 None。"""
    s = clean_text(value).upper()
    if not s:
        return None
    if s in {"男", "男生", "M", "MALE", "1", "1.0"}:
        return "M"
    if s in {"女", "女生", "F", "FEMALE", "2", "2.0"}:
        return "F"
    if s.startswith("男"):
        return "M"
    if s.startswith("女"):
        return "F"
    return None


def to_decimal(value: object) -> Decimal | None:
    """转为 Decimal；空值、非数值返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, float) and value != value:
        return None
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    s = clean_text(value)
    if not s:
        return None
    s = s.replace("+", "").replace("Ｄ", "").replace("度", "").replace(",", "")
    s = s.replace("−", "-").replace("—", "-").replace("－", "-")
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return None


def decimal_places(value: Decimal) -> int:
    """数值的有效小数位数（4.50 -> 1，4.55 -> 2，5 -> 0）。"""
    exp = value.normalize().as_tuple().exponent
    return -exp if exp < 0 else 0


_NORMALIZE_OK = {
    "是": "是", "否": "否",
    "Y": "是", "N": "否",
    "YES": "是", "NO": "否",
    "TRUE": "是", "FALSE": "否",
    "1": "是", "0": "否",
    "1.0": "是", "0.0": "否",
}


def normalize_ok_mirror(value: object) -> str | None:
    """OK镜字段归一为「是」/「否」；其他返回 None。"""
    s = clean_text(value).upper()
    if not s:
        return None
    return _NORMALIZE_OK.get(s)


def is_undetected(va: Decimal | None) -> bool:
    """裸眼视力是否为「无法检测」代码 9。"""
    return va is not None and va == Decimal("9")
