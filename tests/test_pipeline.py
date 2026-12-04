from pathlib import Path

import pytest
from openpyxl import load_workbook

from visioncheck.io_loader import LoadError, load_table
from visioncheck.pipeline import run_check

FIX = Path(__file__).resolve().parent / "fixtures"


def test_normal_is_clean(tmp_path):
    outcome = run_check(FIX / "normal.xlsx", out_dir=tmp_path)
    assert outcome.table.n_rows == 5
    assert outcome.counts["P0"] == 0
    assert outcome.counts["P1"] == 0
    assert outcome.counts["P3"] == 0
    assert outcome.report_path is not None and outcome.report_path.exists()


def test_longitudinal_rules(tmp_path):
    outcome = run_check(FIX / "normal.xlsx", FIX / "history.xlsx", out_dir=tmp_path)
    rules = {i.rule for i in outcome.issues}
    assert "P2-DROP" in rules        # 王五 5.0 → 4.6
    assert "P2-MYOPIA" in rules      # 赵六 -1.50 → -3.00
    assert "P2-REVERSE" in rules     # 钱七 -3.50 → 0.00
    assert outcome.counts["P2"] >= 3


def test_batch_copy(tmp_path):
    outcome = run_check(FIX / "fake_batch.xlsx", out_dir=tmp_path)
    assert outcome.counts["P3"] == 6
    assert all(i.level.value == "P3" for i in outcome.issues)


def test_logic_rules(tmp_path):
    outcome = run_check(FIX / "logic_error.xlsx", out_dir=tmp_path)
    rules = {i.rule for i in outcome.issues}
    assert "P1-HM" in rules          # 高度近视 + 视力 4.8
    assert "P1-HH" in rules          # 高度远视 + 视力 5.0
    assert "P1-LOWVA" in rules       # 视力 4.0 但屈光正常
    assert "P1-AXIS" in rules        # 柱镜 0 轴位非 0 / 柱镜非 0 轴位 0
    assert outcome.counts["P1"] == 8  # OK镜=是 的 L005 被跳过


def test_messy_header_detected(tmp_path):
    table = load_table(FIX / "messy_header.xlsx")
    assert table.header_row == 3
    assert table.n_rows == 2


def test_garbage_does_not_crash(tmp_path):
    outcome = run_check(FIX / "garbage.xlsx", out_dir=tmp_path)
    assert outcome.counts["P0"] >= 6
    assert all(i.level.value == "P0" for i in outcome.issues)


def test_conflict_is_blocked(tmp_path):
    outcome = run_check(
        FIX / "conflict_current.xlsx", FIX / "conflict_history.xlsx",
        use_id=False, out_dir=tmp_path,
    )
    assert outcome.match is not None
    assert outcome.match.pairs == []
    assert len(outcome.match.conflicts) == 1


def test_id_first_matching(tmp_path):
    outcome = run_check(
        FIX / "conflict_current.xlsx", FIX / "conflict_history.xlsx",
        use_id=True, out_dir=tmp_path,
    )
    assert outcome.match is not None
    assert len(outcome.match.pairs) == 2   # 学籍号不同 → 各自配对


def test_report_structure(tmp_path):
    outcome = run_check(FIX / "normal.xlsx", FIX / "history.xlsx", out_dir=tmp_path)
    wb = load_workbook(outcome.report_path)
    ws = wb["视力数据"]
    headers = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
    assert headers[-4:] == ["P0_格式错误", "P1_逻辑可疑", "P2_同比异常", "P3_批量雷同"]
    assert headers[0] == "学籍号"
    # 王五（第 4 行）左眼视力应被标黄
    assert ws.cell(4, 6).fill.start_color.rgb == "FFFFF2CC"
    assert ws.cell(4, 17).value  # P2 列有内容
    wb.close()


def test_xls_rejected():
    with pytest.raises(LoadError):
        load_table(FIX / "not_exist.xls")
