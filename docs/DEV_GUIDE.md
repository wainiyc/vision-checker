# 开发文档 DEV_GUIDE

> 整体设计说明：需求映射、技术栈、模块划分、核心数据结构与流程、测试与部署。
> 最后更新：2026-12-05 ｜ 对应 PRD：V3.0 ｜ 当前版本：v0.1.0

---

## 1. 需求映射

| PRD 条目 | 落地模块 | 说明 |
| --- | --- | --- |
| 3.x 界面交互 | `ui/main_window.py`、`ui/widgets.py`、`ui/style.py` | 无边框窗口、双卡片、Toggle、渐变按钮、进度条、遮罩弹窗 |
| 3.x 多线程 | `ui/worker.py` | `CheckWorker(QThread)`，progress / succeeded / failed 三信号 |
| 4.1 归一化与清洗 | `normalize.py` | 拼音姓名、日期六格式+序列号、性别、NFKC、数值 Decimal |
| 4.2 匹配与冲突 | `matcher.py` | 学籍号优先 → 三元组回落；多重命中拦截 |
| 4.3 P0 | `validators/p0_format.py` | 9 条格式规则 |
| 4.3 P1 / P3 | `validators/p1_logic.py` | 4 条矛盾规则 + 批量雷同 |
| 4.3 P2 | `validators/p2_longitudinal.py` | 4 条趋势规则 |
| 5.1 报告输出 | `report_writer.py` | 复制原表 + 追加 4 列 + 条件着色 |
| 5.2 容错 | `io_loader.py`、`ui/main_window.py` | `LoadError` → 弹窗，不闪退 |
| — | `pipeline.py` | 串联全流程，UI 与测试共用 |

## 2. 技术栈

| 层 | 选型 | 理由 |
| --- | --- | --- |
| GUI | PyQt6 + QSS | 无边框与自绘控件支持好，打包体积可控 |
| 数据容器 | pandas | 仅作为 DataFrame 容器，不做 IO |
| Excel 读写 | openpyxl | 保留原格式（列宽/字体/合并）是硬需求 |
| 拼音 | pypinyin | `lazy_pinyin` 无声调全拼 |
| 打包 | PyInstaller | onefile + windowed，PyQt6 官方 hook |
| 测试 | pytest | 纯函数单测为主 |
| PDF | Qt `QTextDocument + QPdfWriter` | 零额外依赖，中文渲染正常 |

> **关键约束**：读表用 openpyxl 直接读单元格（`data_only=True`），写报告用「复制文件 + 重新打开副本」的方式，绝不用 `df.to_excel`，否则原表格式全丢。

## 3. 模块划分与职责

| 模块 | 职责 | 主要接口 |
| --- | --- | --- |
| `config.py` | 阈值、字段常量、列名识别、`Issue`/`LoadedTable` | `classify_column`、`map_columns` |
| `normalize.py` | 字段标准化，全部返回 `None` 而非抛错 | `name_key`、`normalize_date`、`normalize_gender`、`to_decimal`、`decimal_places` |
| `io_loader.py` | 打开工作簿、探测表头、构造 DataFrame | `load_table` → `LoadedTable`、`quick_row_count` |
| `matcher.py` | 匹配键生成、一对一匹配、冲突组 | `match_tables` → `MatchResult` |
| `pipeline.py` | 编排：读表→P0→P1→P3→匹配→P2→写报告 | `run_check` → `CheckOutcome` |
| `report_writer.py` | 复制、追加列、着色、命名 | `write_report`、`build_output_path`、`summarize` |
| `ui/worker.py` | 后台线程包装 `run_check` | `CheckWorker` |
| `ui/main_window.py` | 窗口、事件、遮罩管理 | `MainWindow` |
| `ui/widgets.py` | 自绘控件与弹窗 | `TitleBar`、`ToggleSwitch`、`FileCard`、`ResultOverlay`、`MessageOverlay` |

## 4. 核心数据结构

```python
class Level(str, Enum):        # P0 / P1 / P2 / P3
    ...

@dataclass
class Issue:
    row: int                   # DataFrame 位置索引
    level: Level
    rule: str                  # 规则码，如 "P0-VA-RANGE"
    message: str               # 中文提示，写入追加列
    fields: tuple[str, ...]    # 需着色的标准字段名

@dataclass
class LoadedTable:
    path: Path
    sheet_name: str
    header_row: int            # Excel 表头行号（1-based）
    df: pd.DataFrame           # 列名为标准字段，索引 0..n-1
    columns: dict[str, int]    # 标准字段 -> Excel 列号
    excel_rows: list[int]      # df 索引 -> Excel 行号（跳过空行后仍准确）

@dataclass
class MatchResult:
    pairs: list[tuple[int, int]]        # (本期索引, 上期索引)
    conflicts: list[ConflictGroup]      # 多重命中，全部排除
    only_current: list[int]
    only_history: list[int]

@dataclass
class CheckOutcome:
    table, issues, counts, report_path, match, notes, elapsed
```

**标准字段**：`学籍号 / 姓名 / 性别 / 出生日期 / 年级班级 / 左眼裸眼视力 / 右眼裸眼视力 / 左眼球镜S / 左眼柱镜C / 左眼轴位A / 右眼球镜S / 右眼柱镜C / 右眼轴位A / OK镜`

## 5. 核心流程

```
用户选文件
  ↓  ui/worker.py: CheckWorker.run()
load_table()          读 workbook → 探测表头 → DataFrame      progress 5→20
  ↓
p0_format.check_table()                                        progress 20→45
  ↓
p1_logic.check_table()                                         progress 45→60
  ↓
p1_logic.check_batch()                                         progress 60
  ↓
[有历史表] load_table(history) → match_tables() → p2.check_pair()  progress 68→84
  ↓
write_report()        复制 → 追加 4 列 → 着色 → 另存         progress 92
  ↓
succeeded.emit(outcome)  → UI 显示 ResultOverlay
```

异常路径：`LoadError` → `failed.emit(str)` → `MessageOverlay`；其他异常统一包装为「检测过程出错：…」，绝不静默退出。

## 6. 校验规则实现细节

**P0 判定顺序**（每字段）：空 → 非数字 → 特殊值（视力 9）→ 范围 → 小数位。视力 9 直接放行，不参与范围与小数位判断。

**小数位判定**：`decimal_places(Decimal("4.50")) == 1`，用 `Decimal.normalize().as_tuple().exponent`，避免浮点误差。

**P1 边界**：全部使用 `Decimal` 比较，`-6.00 <= S` 与 `VA >= 4.5` 为闭区间；OK镜=是 在函数入口直接 return；视力为 9 时 `va_ok=False`，跳过矛盾判断。

**P3 窗口**：把每行 6 个屈光值转成 `tuple[Decimal|None]`，逐段扫描连续相同值；六值全空的行不算雷同；`Decimal("2.0") == Decimal("2.00")` 且 hash 一致，天然兼容不同精度写法。

**P2 方向**：全部按「变差」判定——视力取 `上期 - 本期 >= 0.4`；球镜取 `上期 - 本期 >= 1.50`（更负）；散光取 `|本期| - |上期| >= 1.00`。反转规则要求 `上期 <= -3.00 且 本期 > -0.50 且 OK镜 ≠ 是`。

## 7. 报告格式

- 文件名：`【检测报告】_<原文件名>_<YYYYMMDD>.xlsx`，同名自动追加 `(2)`
- 追加列：`P0_格式错误 | P1_逻辑可疑 | P2_同比异常 | P3_批量雷同`，表头加粗 + 浅绿底 `FFE4F2EE`，列宽 46
- 着色：P0 `FFF2CCCC`，P1/P2/P3 `FFFFF2CC`；先黄后红，保证 P0 优先
- 多问题合并：同一行同级多条用「；」连接并去重

## 8. 测试与部署

**测试现状**：57 项 pytest 全通过（`pytest -q`，约 1.3 秒）

| 文件 | 覆盖 |
| --- | --- |
| `test_normalize.py` | 日期 12 种输入、姓名拼音、性别、OK镜、数值解析、小数位、NFKC |
| `test_pipeline.py` | 合规表零误报、P2 三类规则、P3 雷同、P1 四类规则、多行标题、脏数据不崩、冲突拦截、学籍号优先、报告列与着色、`.xls` 拒绝 |

**fixtures**（`tests/make_fixtures.py` 生成，全部合成数据）

| 文件 | 用途 |
| --- | --- |
| `normal.xlsx` | 5 人合规，期望 P0/P1/P3 全 0 |
| `history.xlsx` | 上期数据，含断崖下跌、近视暴涨、异常反转、转学各 1 例 |
| `fake_batch.xlsx` | 连续 6 行屈光完全相同 |
| `logic_error.xlsx` | 高度近视/远视、极差视力、轴位矛盾、OK镜豁免各 1 例 |
| `messy_header.xlsx` | 前两行为标题与填报说明 |
| `garbage.xlsx` | 视力「看不清」、屈光「-」、U+2212 减号 |
| `conflict_current/history.xlsx` | 同名同生日 2 人，用于验证冲突拦截 |

**构建**

```bash
pyinstaller build/vision_checker.spec --noconfirm --distpath dist --workpath build/temp
python scripts/md2pdf.py docs/操作手册.md "dist/操作手册.pdf"
```

打包注意：入口脚本名 `vision_checker.py` 与业务包名必须不同（当前包名为 `visioncheck`），否则 PyInstaller 会把包解析成入口脚本自身，运行时报 `ModuleNotFoundError`。
