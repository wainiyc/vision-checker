"""P1 级：逻辑合理性校验 + P3 批量雷同检测。

OK镜 = 是 的学生整组跳过 P1；裸眼视力为 9（无法检测）时不参与矛盾判断。
"""
from __future__ import annotations

from decimal import Decimal

from ..config import (
    F_LA,
    F_LC,
    F_LS,
    F_LVA,
    F_OK,
    F_RA,
    F_RC,
    F_RS,
    F_RVA,
    REFRACTION_FIELDS,
    P1_ASTIG_AXIS,
    P1_HIGH_HYPEROPIA_S,
    P1_HIGH_HYPEROPIA_VA,
    P1_HIGH_MYOPIA_S,
    P1_HIGH_MYOPIA_VA,
    P1_LOW_VA,
    P1_NORMAL_REFRACTION,
    P3_MIN_RUN,
    Issue,
    Level,
    LoadedTable,
)
from ..normalize import clean_text, normalize_ok_mirror, to_decimal

_NINE = Decimal("9")
_EYES = (
    (F_LVA, F_LS, F_LC, F_LA, "左眼"),
    (F_RVA, F_RS, F_RC, F_RA, "右眼"),
)


def check_row(row, idx: int) -> list[Issue]:
    if normalize_ok_mirror(row.get(F_OK)) == "是":
        return []

    out: list[Issue] = []
    for va_f, s_f, c_f, a_f, label in _EYES:
        va = to_decimal(row.get(va_f))
        sph = to_decimal(row.get(s_f))
        cyl = to_decimal(row.get(c_f))
        axis = to_decimal(row.get(a_f))
        va_ok = va is not None and va != _NINE

        if va_ok and sph is not None:
            if sph <= Decimal(str(P1_HIGH_MYOPIA_S)) and va >= Decimal(str(P1_HIGH_MYOPIA_VA)):
                out.append(
                    Issue(
                        idx, Level.P1, "P1-HM",
                        f"{label}球镜 {_fmt(sph)}（高度近视）但裸眼视力 {_fmt(va)}，明显矛盾",
                        (va_f, s_f),
                    )
                )
            if sph >= Decimal(str(P1_HIGH_HYPEROPIA_S)) and va >= Decimal(str(P1_HIGH_HYPEROPIA_VA)):
                out.append(
                    Issue(
                        idx, Level.P1, "P1-HH",
                        f"{label}球镜 +{_fmt(sph)}（高度远视）但裸眼视力 {_fmt(va)}，明显矛盾",
                        (va_f, s_f),
                    )
                )

        if va_ok and sph is not None and cyl is not None:
            limit = Decimal(str(P1_NORMAL_REFRACTION))
            if (
                va <= Decimal(str(P1_LOW_VA))
                and abs(sph) <= limit
                and abs(cyl) <= limit
            ):
                out.append(
                    Issue(
                        idx, Level.P1, "P1-LOWVA",
                        f"{label}裸眼视力仅 {_fmt(va)}，但屈光度接近正常（S {_fmt(sph)} / C {_fmt(cyl)}）",
                        (va_f, s_f, c_f),
                    )
                )

        if cyl is not None and axis is not None:
            if cyl == 0 and axis != 0:
                out.append(
                    Issue(
                        idx, Level.P1, "P1-AXIS",
                        f"{label}柱镜为 0 但轴位为 {_fmt(axis)}，数据矛盾",
                        (c_f, a_f),
                    )
                )
            if abs(cyl) >= Decimal(str(P1_ASTIG_AXIS)) and axis == 0:
                out.append(
                    Issue(
                        idx, Level.P1, "P1-AXIS",
                        f"{label}柱镜 {_fmt(cyl)} 但轴位为 0，数据矛盾",
                        (c_f, a_f),
                    )
                )
    return out


def check_table(table: LoadedTable) -> list[Issue]:
    out: list[Issue] = []
    for i, row in table.df.iterrows():
        out.extend(check_row(row, int(i)))
    return out


def check_batch(table: LoadedTable) -> list[Issue]:
    """连续 ≥5 行双眼 S/C/A 共 6 个屈光值完全相同 → P3。"""
    df = table.df
    available = [f for f in REFRACTION_FIELDS if f in df.columns]
    if len(available) < 4:
        return []

    keys: list[tuple] = []
    for _, row in df.iterrows():
        keys.append(tuple(_cell_key(row.get(f)) for f in REFRACTION_FIELDS))

    issues: list[Issue] = []
    n = len(keys)
    start = 0
    while start < n:
        if all(k is None for k in keys[start]):
            start += 1
            continue
        end = start
        while end + 1 < n and keys[end + 1] == keys[start]:
            end += 1
        run = end - start + 1
        if run >= P3_MIN_RUN:
            for pos in range(start, end + 1):
                issues.append(
                    Issue(
                        pos, Level.P3, "P3-COPY",
                        f"连续 {run} 行双眼屈光数据完全相同，疑似批量复制",
                        REFRACTION_FIELDS,
                    )
                )
        start = end + 1
    return issues


def _cell_key(value) -> Decimal | None:
    if not clean_text(value):
        return None
    return to_decimal(value)


def _fmt(value: Decimal) -> str:
    return f"{value.normalize():f}"
