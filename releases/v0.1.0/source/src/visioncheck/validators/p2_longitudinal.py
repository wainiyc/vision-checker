"""P2 级：跨学期纵向对比异常。

只在两表匹配成功后调用；裸眼视力为 9 时不参与视力趋势判断。
"""
from __future__ import annotations

from decimal import Decimal

import pandas as pd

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
    P2_ASTIG_GAIN,
    P2_MYOPIA_GAIN,
    P2_REVERSE_CUR_S,
    P2_REVERSE_HIST_S,
    P2_VA_DROP,
    Issue,
    Level,
)
from ..normalize import normalize_ok_mirror, to_decimal

_NINE = Decimal("9")
_EYES = (
    (F_LVA, F_LS, F_LC, F_LA, "左眼"),
    (F_RVA, F_RS, F_RC, F_RA, "右眼"),
)


def check_pair(cur_row: pd.Series, hist_row: pd.Series, idx: int) -> list[Issue]:
    out: list[Issue] = []
    ok_now = normalize_ok_mirror(cur_row.get(F_OK)) == "是"

    for va_f, s_f, c_f, a_f, label in _EYES:
        va_cur = _valid_va(to_decimal(cur_row.get(va_f)))
        va_hist = _valid_va(to_decimal(hist_row.get(va_f)))
        if va_cur is not None and va_hist is not None:
            drop = va_hist - va_cur
            if drop >= Decimal(str(P2_VA_DROP)):
                out.append(
                    Issue(
                        idx, Level.P2, "P2-DROP",
                        f"{label}裸眼视力由 {_fmt(va_hist)} 降至 {_fmt(va_cur)}，跌幅 {_fmt(drop)}",
                        (va_f,),
                    )
                )

        s_cur = to_decimal(cur_row.get(s_f))
        s_hist = to_decimal(hist_row.get(s_f))
        if s_cur is not None and s_hist is not None:
            gain = s_hist - s_cur
            if gain >= Decimal(str(P2_MYOPIA_GAIN)):
                out.append(
                    Issue(
                        idx, Level.P2, "P2-MYOPIA",
                        f"{label}球镜由 {_fmt(s_hist)} 变为 {_fmt(s_cur)}，半年增长 {_fmt(gain)}D",
                        (s_f,),
                    )
                )
            if (
                not ok_now
                and s_hist <= Decimal(str(P2_REVERSE_HIST_S))
                and s_cur > Decimal(str(P2_REVERSE_CUR_S))
            ):
                out.append(
                    Issue(
                        idx, Level.P2, "P2-REVERSE",
                        f"{label}球镜由上期 {_fmt(s_hist)}（重度近视）变为 {_fmt(s_cur)}，"
                        f"且未标注 OK镜，疑似录入错误",
                        (s_f,),
                    )
                )

        c_cur = to_decimal(cur_row.get(c_f))
        c_hist = to_decimal(hist_row.get(c_f))
        if c_cur is not None and c_hist is not None:
            gain = abs(c_cur) - abs(c_hist)
            if gain >= Decimal(str(P2_ASTIG_GAIN)):
                out.append(
                    Issue(
                        idx, Level.P2, "P2-ASTIG",
                        f"{label}柱镜绝对值由 {_fmt(abs(c_hist))} 增至 {_fmt(abs(c_cur))}，"
                        f"散光增长 {_fmt(gain)}D",
                        (c_f,),
                    )
                )
    return out


def _valid_va(value: Decimal | None) -> Decimal | None:
    if value is None or value == _NINE:
        return None
    return value


def _fmt(value: Decimal) -> str:
    return f"{value.normalize():f}"
