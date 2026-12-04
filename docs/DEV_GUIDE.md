# 开发文档 DEV_GUIDE

> 整体设计说明：需求映射、技术栈、模块划分、核心数据结构与流程、测试与部署。
> 最后更新：2026-12-04 ｜ 对应 PRD：V3.0

---

## 1. 需求映射

| PRD 条目 | 落地模块 | 说明 |
| --- | --- | --- |
| 4.1 归一化与清洗 | `normalize.py` | 姓名拼音、日期、性别、NFKC |
| 4.2 匹配与冲突处理 | `matcher.py` | 三元组匹配 / 学籍号优先 / 多重命中拦截 |
| 4.3 P0 基础格式 | `validators/p0_format.py` | 范围、精度、必填 |
| 4.3 P1 逻辑合理性 | `validators/p1_logic.py` | 4 条矛盾规则 + 批量雷同（输出到 P3 列） |
| 4.3 P2 纵向对比 | `validators/p2_longitudinal.py` | 4 条趋势规则 |
| 5.1 报告输出 | `report_writer.py` | 追加 4 列 + 单元格高亮 |
| 5.2 容错 | `io_loader.py` + `ui/main_window.py` | 异常捕获 → 弹窗提示，绝不闪退 |
| 3.x 界面交互 | `ui/` + `style.qss` | 无边框窗口、双卡片、Toggle、渐变按钮、进度条、结果弹窗 |
| 6 阶段三 | `ui/worker.py` | QThread 执行检测，信号回传进度 |

## 2. 技术栈

| 层 | 选型 | 理由 |
| --- | --- | --- |
| GUI | PyQt6 + QSS | 成熟、可做无边框与自定义样式、打包体积可接受 |
| 数据 | pandas | 表格读写与向量化清洗 |
| Excel 写入 | openpyxl | 能在保留原格式的前提下追加列与改单元格样式（pandas 会丢格式） |
| 拼音 | pypinyin | 懒汉式 `lazy_pinyin`，无声调 |
| 打包 | PyInstaller | `--onefile --windowed`，PyQt6 有官方 hook |
| 测试 | pytest + pytest-qt | 纯函数单测 + 关键界面冒烟 |

> 关键约束：**读用 pandas，写用 openpyxl 直接操作原 workbook**。不能用 `df.to_excel`，否则原有列宽、字体、合并单元格会丢失。

## 3. 模块划分与职责

| 模块 | 职责 | 对外接口（约定） |
| --- | --- | --- |
| `config.py` | 阈值、列名别名、等级枚举 | 常量 + `COLUMN_ALIASES` 字典 |
| `io_loader.py` | 打开工作簿、定位表头、读到 `DataFrame` | `load_table(path) -> LoadedTable` |
| `normalize.py` | 字段标准化 | `norm_name/norm_date/norm_gender/norm_text` |
| `matcher.py` | 生成匹配键、建立一对一映射 | `build_index(df) -> (index, conflicts)`、`match(cur, hist)` |
| `validators/p0_format.py` | 格式红线 | `check(row, ctx) -> list[Issue]` |
| `validators/p1_logic.py` | 逻辑矛盾、批量雷同 | `check_row(row, ctx)` / `check_batch(df)` |
| `validators/p2_longitudinal.py` | 纵向趋势 | `check_pair(cur_row, hist_row) -> list[Issue]` |
| `report_writer.py` | 复制原表 → 追加列 → 上色 → 保存 | `write_report(src, issues_by_row, out_path)` |
| `ui/worker.py` | 编排全流程、发进度信号 | `CheckWorker(QThread)` |
| `ui/main_window.py` | 界面与事件 | `MainWindow(QMainWindow)` |

## 4. 核心数据结构

```python
# config.py
class Level(str, Enum):
    P0 = "P0"   # 格式错误，拦截上报
    P1 = "P1"   # 逻辑可疑
    P2 = "P2"   # 同比异常
    P3 = "P3"   # 批量雷同

@dataclass
class Issue:
    row_index: int          # DataFrame 行号（0-based）
    excel_row: int          # 对应 Excel 行号（含表头偏移，用于上色）
    level: Level
    rule: str               # 规则短码，如 "P0-VA-RANGE"
    field: str              # 涉及字段，如 "左眼裸眼视力"
    message: str            # 中文提示，写入追加列
    cell_cols: list[str]    # 需要着色的原始列名

@dataclass
class LoadedTable:
    path: Path
    sheet: str
    header_row: int         # Excel 中的表头行号（1-based）
    df: pd.DataFrame        # 列名已 strip 并映射为标准名
    raw_columns: list[str]  # 原始列名顺序，用于回写
```

**标准字段名**（内部统一，映射自各校表头别名）：

`学籍号 / 姓名 / 性别 / 出生日期 / 年级班级 / 左眼裸眼视力 / 右眼裸眼视力 / 左眼球镜S / 左眼柱镜C / 左眼轴位A / 右眼球镜S / 右眼柱镜C / 右眼轴位A / OK镜`

列名别名在 `config.COLUMN_ALIASES` 中维护，例如：
`"左眼裸眼视力": ["左眼视力", "左裸眼视力", "左眼裸视力", "视力左"]`

## 5. 核心流程

```
用户选文件
   ↓
load_table()          读 workbook → 探测表头 → DataFrame（失败抛 LoadError）
   ↓
normalize()           姓名转拼音、日期统一、性别 M/F、NFKC
   ↓
p0 / p1 / p3          逐行校验 + 全表雷同扫描（仅当期）
   ↓
[有历史表] matcher    三元组建索引 → 一对一匹配 → 冲突/单向缺失分类
   ↓
[有历史表] p2         对成功匹配的成对记录做趋势判断
   ↓
report_writer()       复制原文件 → 追加 4 列 → 按 Issue 着色 → 保存
   ↓
emit finished(统计结果, 输出路径)  → UI 弹窗
```

进度条分段（对应 `worker.progress` 信号）：读表 10% → 归一化 20% → P0/P1/P3 60% → 匹配/P2 80% → 写报告 100%。

## 6. 校验规则参数表

### P0 格式

| 规则码 | 字段 | 判定 |
| --- | --- | --- |
| P0-VA-REQ | 裸眼视力 | 空值 / 非数字 → 错误 |
| P0-VA-RANGE | 裸眼视力 | 不在 3.0–5.3 且不等于 9 → 错误 |
| P0-VA-DEC | 裸眼视力 | 小数位 > 1 → 错误 |
| P0-S-RANGE | 球镜 S | 不在 -20.00–+20.00 → 错误 |
| P0-S-DEC | 球镜 S | 小数位 > 2 → 错误 |
| P0-C-RANGE | 柱镜 C | 不在 -20.00–+20.00 → 错误 |
| P0-C-DEC | 柱镜 C | 小数位 > 2 → 错误 |
| P0-A-RANGE | 轴位 A | 非 0–180 整数 → 错误 |
| P0-OK-REQ | OK镜 | 空 / 非「是/否」 → 错误 |

### P1 逻辑（OK镜=是 的学生跳过）

| 规则码 | 判定 |
| --- | --- |
| P1-HM | S ≤ -6.00 且 裸眼视力 ≥ 4.5 |
| P1-HH | S ≥ +3.00 且 裸眼视力 ≥ 4.8 |
| P1-LOWVA | 裸眼视力 ≤ 4.0 且 S、C 均在 [-0.50, +0.50] |
| P1-AXIS | (C == 0 且 A ≠ 0) 或 (\|C\| ≥ 0.50 且 A == 0) |
| P3-COPY | 连续 ≥5 行，双眼 S/C/A 共 6 个值完全相同（→ 写入 P3 列） |

### P2 纵向（需历史表且匹配成功）

| 规则码 | 判定 |
| --- | --- |
| P2-DROP | 本期裸眼视力 − 上期 ≤ -0.4 |
| P2-MYOPIA | 本期 S − 上期 S ≤ -1.50（近视加深） |
| P2-ASTIG | 本期 \|C\| − 上期 \|C\| ≥ +1.00 |
| P2-REVERSE | 上期 S ≤ -3.00 且 本期 S > -0.50 且 OK镜 ≠ 是 |

> 阈值全部集中在 `config.py`，便于按地区口径调整。

## 7. 报告格式

- 文件名：`【检测报告】_<原文件名去扩展名>_<YYYYMMDD>.xlsx`
- 输出位置：默认与源文件同目录，可选自定义（UI 提供「打开结果文件夹」）
- 追加列（最右侧，顺序固定）：`P0_格式错误 | P1_逻辑可疑 | P2_同比异常 | P3_批量雷同`
- 单元格着色：P0 → 浅红 `FFF2CCCC`；P1/P2/P3 → 浅黄 `FFFFF2CC`；仅对 Issue 涉及的原始单元格上色
- 追加列表头加粗 + 浅灰底，列宽自适应

## 8. 测试与部署

**测试策略**

| 类型 | 范围 | 方式 |
| --- | --- | --- |
| 单测 | normalize / matcher / 各 validator | pytest，构造 dict → 断言 Issue 列表 |
| 集成 | 读表 → 校验 → 写报告 | 用 `tests/fixtures/*.xlsx` 合成数据，断言输出文件列数与着色 |
| 容错 | 空文件、合并表头、全中文文本、`.xls` | 断言抛 `LoadError` 且 UI 弹窗文案正确 |
| 界面 | 主窗口启动、信号连接 | pytest-qt 冒烟 |

**fixtures 规划**（全部合成，无真实学生信息）

- `normal.xlsx` — 完全合规，期望 0 误报
- `fake_batch.xlsx` — 连续 6 行屈光完全相同，期望 P3 命中
- `logic_error.xlsx` — 高度近视+视力 5.0 等矛盾组合
- `messy_header.xlsx` — 前两行为标题、第三行才是表头
- `garbage.xlsx` — 视力列全为「看不清」，期望 P0 报错不崩溃
- `hist_last_term.xlsx` — 与 `normal.xlsx` 配对，含断崖下跌样例

**部署**：PyInstaller `--onefile --windowed --name vision_checker_v3`，图标与版本信息写入 spec；产物上传 GitHub Release，`releases/vX.Y.Z/bin/BUILD.md` 记录 sha256。
