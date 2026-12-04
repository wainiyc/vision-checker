import datetime as dt
from decimal import Decimal

import pytest

from visioncheck.normalize import (
    clean_text,
    decimal_places,
    name_key,
    normalize_date,
    normalize_gender,
    normalize_ok_mirror,
    to_decimal,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("1990/1/2", "1990-01-02"),
        ("1990-01-02", "1990-01-02"),
        ("1990年1月2日", "1990-01-02"),
        ("1990.1.2", "1990-01-02"),
        ("19900102", "1990-01-02"),
        ("2010/03/05 0:00:00", "2010-03-05"),
        (dt.date(2010, 3, 5), "2010-03-05"),
        (dt.datetime(2010, 3, 5, 8, 30), "2010-03-05"),
        ("", None),
        (None, None),
        ("不详", None),
        ("2010-13-45", None),
    ],
)
def test_normalize_date(raw, expected):
    assert normalize_date(raw) == expected


def test_excel_serial_date():
    day = dt.date(2010, 3, 5)
    serial = (day - dt.date(1899, 12, 30)).days
    assert normalize_date(serial) == "2010-03-05"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("张 三", "zhangsan"),
        ("李四（转学）", "lisi"),
        ("  王五 ", "wangwu"),
        ("", ""),
        (None, ""),
    ],
)
def test_name_key(raw, expected):
    assert name_key(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("男", "M"), ("男生", "M"), ("M", "M"), ("1", "M"), ("1.0", "M"),
        ("女", "F"), ("女生", "F"), ("f", "F"), ("2.0", "F"),
        ("未知", None), ("", None),
    ],
)
def test_normalize_gender(raw, expected):
    assert normalize_gender(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [("是", "是"), ("否", "否"), ("Y", "是"), ("N", "否"), ("1", "是"), ("0", "否"), ("也许", None)],
)
def test_normalize_ok_mirror(raw, expected):
    assert normalize_ok_mirror(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [("−1.00", Decimal("-1.00")), ("+2.5", Decimal("2.5")), ("４.８", Decimal("4.8")),
     ("", None), ("看不清", None), (None, None)],
)
def test_to_decimal(raw, expected):
    assert to_decimal(raw) == expected


@pytest.mark.parametrize(
    "raw,expected",
    [(Decimal("4.50"), 1), (Decimal("4.55"), 2), (Decimal("5"), 0), (Decimal("-0.75"), 2)],
)
def test_decimal_places(raw, expected):
    assert decimal_places(raw) == expected


def test_clean_text_nfkc():
    assert clean_text("　张 三 ") == "张 三"
    assert clean_text(float("nan")) == ""
