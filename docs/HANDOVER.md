# 交接文档 HANDOVER

> 目标：任何接手者（或另一个 AI）读完本文即可继续开发，无需回溯历史对话。
> 最后更新：2026-12-05 ｜ 当前版本：v0.1.0（已可用）

---

## 1. 当前完成度

| 模块 | 状态 | 文件 |
| --- | --- | --- |
| 工程骨架 / 版本控制 | ✅ | 仓库根目录 |
| 表格读取与表头探测 | ✅ | `io_loader.py` |
| 归一化与清洗 | ✅ | `normalize.py` |
| P0 格式校验 | ✅ | `validators/p0_format.py` |
| P1 逻辑校验 | ✅ | `validators/p1_logic.py` |
| P3 批量雷同 | ✅ | `validators/p1_logic.py` |
| 身份匹配与冲突拦截 | ✅ | `matcher.py` |
| P2 纵向对比 | ✅ | `validators/p2_longitudinal.py` |
| 报告渲染 | ✅ | `report_writer.py` |
| 流水线编排 | ✅ | `pipeline.py` |
| 界面与多线程 | ✅ | `ui/` |
| 打包 exe | ✅ | `build/vision_checker.spec` |
| 操作手册 PDF | ✅ | `dist/操作手册.pdf` |
| 单元测试 | ✅ | `tests/`，57 项全通过 |

**整体进度：v0.1.0 全部交付项完成。**

## 2. 已实现功能

**读取与归一化**

- 表头探测：扫描前 10 行，按「姓名/视力/性别/球镜/学籍」关键词打分，阈值 4 分；失败抛 `LoadError` 不猜测
- 列名识别：`config.classify_column()` 用关键词 + 左右眼标记，兼容「左眼视力」「OS」「右眼球镜S」「OD-CYL」等写法；自动排除「矫正视力」列
- 日期：`datetime/date`、Excel 序列号（20000–80000）、`1990/1/2`、`1990-01-02`、`1990年1月2日`、`1990.1.2`、`19900102`、带时间后缀
- 姓名：`pypinyin.lazy_pinyin` 全拼小写，去空格与括号备注
- 数值：`Decimal` 精确解析，兼容全角数字、`+` 号、U+2212 减号、`−`、`度` 后缀

**校验规则**

| 级别 | 规则码 | 判定 |
| --- | --- | --- |
| P0 | VA-REQ / VA-NAN | 视力空 / 非数字 |
| P0 | VA-RANGE | 不在 3.0–5.3 且 ≠ 9 |
| P0 | VA-DEC | 小数位 > 1 |
| P0 | REF-REQ / REF-NAN / REF-RANGE / REF-DEC | 球镜柱镜空、非数字、超 ±20、小数位 > 2 |
| P0 | AXIS-REQ / AXIS-NAN / AXIS-INT / AXIS-RANGE | 轴位空、非数字、非整数、超出 0–180 |
| P0 | OK-REQ / OK-VAL | OK镜空 / 非「是/否」 |
| P1 | HM | S ≤ -6.00 且视力 ≥ 4.5 |
| P1 | HH | S ≥ +3.00 且视力 ≥ 4.8 |
| P1 | LOWVA | 视力 ≤ 4.0 且 \|S\|、\|C\| ≤ 0.50 |
| P1 | AXIS | C=0 且 A≠0，或 \|C\|≥0.50 且 A=0 |
| P3 | COPY | 连续 ≥5 行双眼 S/C/A 六值相同 |
| P2 | DROP | 视力下降 ≥ 0.4 |
| P2 | MYOPIA | 球镜增加 ≥ 1.50D |
| P2 | ASTIG | \|C\| 增加 ≥ 1.00D |
| P2 | REVERSE | 上期 S ≤ -3.00，本期 S > -0.50，且本期非 OK镜 |

**匹配**

- 第一级：学籍号（归一化去空格转大写），两侧唯一则锁定
- 第二级：姓名拼音 + 性别 + 生日，仅处理第一级未匹配且未冲突的行
- 任一表内同键 ≥2 行 → 冲突组，双方全部排除对比，写入提示
- 单向缺失 → 提示文案，不参与对比

**报告**

- `shutil.copy2` 复制原文件 → `openpyxl.load_workbook` → 追加 4 列 → 上色 → 另存
- 追加列起点 = `max(ws.max_column, 已映射列最大号) + 1`
- 上色顺序：先黄后红，保证同一单元格 P0 优先
- 文件名 `【检测报告】_<原名>_<YYYYMMDD>.xlsx`，重名自动加 `(2)`

## 3. 架构与文件结构

```
vision_checker.py                 入口：QApplication + MainWindow
requirements.txt / requirements-dev.txt
src/visioncheck/
├─ config.py                      阈值、字段常量、列名识别、Issue/LoadedTable
├─ normalize.py                   归一化工具（纯函数，无异常抛出）
├─ io_loader.py                   openpyxl 读表 + 表头探测 + LoadError
├─ matcher.py                     匹配引擎 + 冲突组
├─ pipeline.py                    run_check() 编排全流程，UI 与 CLI 共用
├─ report_writer.py               write_report / summarize / build_output_path
├─ validators/
│  ├─ p0_format.py
│  ├─ p1_logic.py                 含 check_batch
│  └─ p2_longitudinal.py
└─ ui/
   ├─ main_window.py              主窗口、无边框、遮罩管理
   ├─ widgets.py                  TitleBar / ToggleSwitch / FileCard / ResultOverlay / MessageOverlay
   ├─ worker.py                   CheckWorker(QThread)
   └─ style.py                    全部 QSS（内嵌字符串，打包无需外部资源）
docs/  HANDOVER.md  DEV_GUIDE.md  操作手册.md  images/
releases/v0.1.0/{source,bin}/
tests/ conftest.py  make_fixtures.py  test_*.py  fixtures/
build/ vision_checker.spec
scripts/ preview.py  smoke_ui.py  md2pdf.py
```

**依赖方向**：`ui → pipeline → (io_loader, validators, matcher, report_writer) → config/normalize`。校验器全部是纯函数，不依赖 Qt，可单独测试。

## 4. 关键技术决策

| # | 决策 | 理由 |
| --- | --- | --- |
| 1 | 源码模块化，交付物单文件 exe | PRD 的「单文件」指免安装形态；2000 行塞一个 `.py` 无法维护 |
| 2 | P3 独立列 | PRD 5.1 要求独立列，4.3 又归在 P1；落地为判定归 P1 家族、单独写 P3 列 |
| 3 | exe 走 GitHub Release | PyQt6 onefile 约 40–60MB，接近 GitHub 单文件上限 |
| 4 | 匹配优先级：学籍号 → 三元组 | 用户确认；UI 开关默认开启，关闭则退化为纯三元组 |
| 5 | 多重命中绝不取第一条 | PRD 核心防错行诉求 |
| 6 | P2 不做「半年」天数折算 | 阈值本身是半年口径，折算会引入错误假设 |
| 7 | QSS 写在 `style.py` 字符串里 | 避免打包后资源路径问题，exe 无外部依赖 |
| 8 | 读用 openpyxl 而非 pandas | 需要保留原表格式；pandas 写入会丢列宽、字体、合并 |
| 9 | 全流程离线 | 学生视力属敏感个人信息 |

## 5. 依赖与运行环境

- 开发：Windows 10/11，Python 3.10+（实测 3.13.14）
- 运行：PyQt6、pandas、openpyxl、pypinyin；构建额外需要 PyInstaller、pytest
- 用户端：Windows x64，无需 Python，双击 exe

## 6. 构建 / 运行 / 测试命令

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements-dev.txt

python vision_checker.py                       # 开发运行
python tests/make_fixtures.py                  # 重建合成测试数据
pytest -q                                      # 单元测试（57 项）
python scripts/preview.py                      # 界面截图到 preview/
python scripts/smoke_ui.py                      # 界面端到端冒烟
python -m PyInstaller build/vision_checker.spec --noconfirm --distpath dist --workpath build/temp
python scripts/md2pdf.py docs/操作手册.md "dist/操作手册.pdf"
```

## 7. PRD 歧义的确认结果

2026-12-04 与用户逐条确认，实现按此执行：

| # | 问题 | 结论 |
| --- | --- | --- |
| 1 | 填 9（无法检测）如何参与判定 | 9 为 P0 合法值；跳过 P1 与 P2 |
| 2 | 批量雷同比哪些字段 | 仅双眼 S/C/A 六值 |
| 3 | P1 排除 OK镜的范围 | 整组跳过 |
| 4 | 同音不同字 | 优先学籍号，冲突时保守拦截 |

实现中按默认值处理、无需再问的：

- 表头探测失败直接报错，不猜测
- `<3.0` 的实际数值判 P0，提示核实或改填 9
- 报告日期取运行当天
- 年级/学期下拉仅影响提示文案，不参与匹配键

## 8. 已知问题与待办

**已知限制**

1. **不支持 `.xls`**：openpyxl 无法读取旧格式，且转存会丢格式，故明确提示用户另存为 `.xlsx`
2. **`.xlsm` 宏不保留**：报告另存为 `.xlsx`，原宏不带走（视力表通常无宏）
3. **同音姓名**（张伟/张玮）在同性别同生日时会被判冲突并跳过对比，属保守策略
4. **表头识别依赖关键词**：若某校表头既不含「姓名」也不含「视力」（如「学生」「双眼视力情况」），会提示格式解析失败
5. **追加列位置**：按 `max_column + 1` 计算，若原表最右侧有大片空白格式列，新列会偏右
6. **P2 不折算时间**：上期与本期若相隔一年，仍按半年阈值判定，可能出现漏报
7. **exe 无数字签名**：首次运行可能触发 Windows SmartScreen 提示，需点「仍要运行」
8. **onefile 启动慢**：首次启动需解压到临时目录，约 3–5 秒

**待办 / 可迭代方向**

- 参数配置界面（阈值可调，适配不同地区口径）
- 年级下拉接入逻辑（如按年级段调整视力参考线）
- 单独导出「仅异常清单」的 CSV
- 报告内增加汇总工作表（各部门问题数、班级分布）
- 支持批量处理整个文件夹

## 9. 下一步建议

1. 用 2–3 所学校的真实脱敏数据跑一遍，重点看 P1/P2 误报率，必要时微调 `config.py` 阈值
2. 若误报集中在「批量雷同」（正常学生六值全 0 也是相同值），可考虑增加「六值不得全为 0」的排除条件
3. 打包体积若需压缩，可移除 pandas（当前仅用于 DataFrame 容器，可改为 list[dict]）

## 10. 版本索引

| 版本 | 日期 | tag | 提交 | 源码 | 产物 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| v0.1.0 | 2026-12-05 | `v0.1.0` | 见 CHANGELOG | `releases/v0.1.0/source/` | `releases/v0.1.0/bin/BUILD.md` | 首个可用版本 |
