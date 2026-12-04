"""P0 级：基础格式校验（红线，拦截上报）。"""
from __future__ import annotations

from decimal import Decimal

from ..config import (
    AXIS_MAX,
    AXIS_MIN,
    CYL_MAX,
    CYL_MIN,
    F_LA,
    F_LC,
    F_LVA,
    F_OK,
    F_RA,
    F_RC,
    F_RVA,
    F_RS,
    F_LS,
    Level,
    SPH_MAX,
    SPH_MIN,
    VA_MAX,
    VA_MIN,
    Issue,
    LoadedTable,
)
from ..normalize import clean_text, decimal_places, normalize_ok_mirror, to_decimal

_NINE = Decimal("9")
_VA_LO = Decimal(str(VA_MIN))
_VA_HI = Decimal(str(VA_MAX))
_REF_LO = Decimal(str(min(SPH_MIN, CYL_MIN)))
_REF_HI = Decimal(str(max(SPH_MAX, CYL_MAX)))
_AXIS_LO = Decimal(str(AXIS_MIN))
_AXIS_HI = Decimal(str(AXIS_MAX))


def check_table(table: LoadedTable) -> list[Issue]:
    issues: list[Issue] = []
    df = table.df
    for i, row in df.iterrows():
        idx = int(i)
        issues.extend(_check_va(row, idx))
        issues.extend(_check_refraction(row, idx))
        issues.extend(_check_axis(row, idx))
        issues.extend(_check_ok_mirror(row, idx))
    return issues


def _check_va(row, idx: int) -> list[Issue]:
    out: list[Issue] = []
    for field, label in ((F_LVA, "左眼"), (F_RVA, "右眼")):
        if field not in row.index:
            continue
        raw = row.get(field)
        text = clean_text(raw)
        if not text:
            out.append(Issue(idx, Level.P0, "P0-VA-REQ", f"{label}裸眼视力为空", (field,)))
            continue
        value = to_decimal(raw)
        if value is None:
            out.append(
                Issue(idx, Level.P0, "P0-VA-NAN", f"{label}裸眼视力「{text}」不是数字", (field,))
            )
            continue
        if value == _NINE:
            continue
        if value < _VA_LO or value > _VA_HI:
            out.append(
                Issue(
                    idx,
                    Level.P0,
                    "P0-VA-RANGE",
                    f"{label}裸眼视力 {_fmt(value)} 超出 {VA_MIN}–{VA_MAX}（无法检测请填 9）",
                    (field,),
                )
            )
        if decimal_places(value) > 1:
            out.append(
                Issue(idx, Level.P0, "P0-VA-DEC", f"{label}裸眼视力只能保留 1 位小数", (field,))
            )
    return out


def _check_refraction(row, idx: int) -> list[Issue]:
    out: list[Issue] = []
    for field, label in (
        (F_LS, "左眼球镜"), (F_LC, "左眼柱镜"), (F_RS, "右眼球镜"), (F_RC, "右眼柱镜"),
    ):
        if field not in row.index:
            continue
        raw = row.get(field)
        text = clean_text(raw)
        if not text:
            out.append(Issue(idx, Level.P0, "P0-REF-REQ", f"{label}为空", (field,)))
            continue
        value = to_decimal(raw)
        if value is None:
            out.append(
                Issue(idx, Level.P0, "P0-REF-NAN", f"{label}「{text}」不是数字", (field,))
            )
            continue
        if value < _REF_LO or value > _REF_HI:
            out.append(
                Issue(
                    idx,
                    Level.P0,
                    "P0-REF-RANGE",
                    f"{label} {_fmt(value)} 超出 -20.00 至 +20.00",
                    (field,),
                )
            )
        if decimal_places(value) > 2:
            out.append(
                Issue(idx, Level.P0, "P0-REF-DEC", f"{label}只能保留 2 位小数", (field,))
            )
    return out


def _check_axis(row, idx: int) -> list[Issue]:
    out: list[Issue] = []
    for field, label in ((F_LA, "左眼轴位"), (F_RA, "右眼轴位")):
        if field not in row.index:
            continue
        raw = row.get(field)
        text = clean_text(raw)
        if not text:
            out.append(Issue(idx, Level.P0, "P0-AXIS-REQ", f"{label}为空", (field,)))
            continue
        value = to_decimal(raw)
        if value is None:
            out.append(
                Issue(idx, Level.P0, "P0-AXIS-NAN", f"{label}「{text}」不是数字", (field,))
            )
            continue
        if value != value.to_integral_value():
            out.append(
                Issue(idx, Level.P0, "P0-AXIS-INT", f"{label} {_fmt(value)} 必须是整数", (field,))
            )
        elif value < _AXIS_LO or value > _AXIS_HI:
            out.append(
                Issue(idx, Level.P0, "P0-AXIS-RANGE", f"{label} {_fmt(value)} 超出 0–180", (field,))
            )
    return out


def _check_ok_mirror(row, idx: int) -> list[Issue]:
    if F_OK not in row.index:
        return []
    raw = row.get(F_OK)
    text = clean_text(raw)
    if not text:
        return [Issue(idx, Level.P0, "P0-OK-REQ", "OK镜未填写（只能填「是」或「否」）", (F_OK,))]
    if normalize_ok_mirror(raw) is None:
        return [
            Issue(
                idx, Level.P0, "P0-OK-VAL",
                f"OK镜填写「{text}」，只能填「是」或「否」", (F_OK,),
            )
        ]
    return []


def _fmt(value: Decimal) -> str:
    return f"{value.normalize():f}"
