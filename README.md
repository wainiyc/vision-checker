# 视力数据体检助手 · vision-checker

面向中小学**校医 / 教务老师**的视力数据自查工具：在向国家平台上报前，一键完成「当期格式与逻辑查错」、「批量造假检测」和「跨学期精准匹配与纵向对比」，输出带红黄高亮的 Excel 整改报告。

**单文件 exe、免安装、双击即用、完全离线，学生数据不出本机。**

![主界面](docs/images/ui-main.png)

## 核心能力

| 能力 | 说明 |
| --- | --- |
| P0 格式校验 | 裸眼视力、球镜/柱镜/轴位、OK镜字段的取值范围与精度 |
| P1 逻辑校验 | 高度近视/远视矛盾、极差视力、散光轴位矛盾（OK镜学生豁免） |
| P3 批量雷同 | 连续 5 行及以上双眼 6 个屈光值完全相同 |
| 身份匹配 | 学籍号优先，回落 姓名拼音 + 性别 + 出生日期；多重命中不猜测 |
| P2 纵向对比 | 视力断崖下跌、近视暴涨、散光暴涨、异常反转 |
| 报告输出 | 原表格式保留 + 右侧追加 P0/P1/P2/P3 四列 + 单元格红黄高亮 |

## 直接使用（老师）

1. 下载 `vision_checker_v3.exe`（见 Releases）；
2. 双击运行，选择本学期表格，按需选择上学期表格；
3. 点「开始检测」，完成后点「打开结果文件夹」。

详细图文说明见 [操作手册](docs/操作手册.md)（PDF 版随 Release 提供）。

## 快速开始（开发）

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python vision_checker.py
```

打包为单文件 exe：

```bash
pyinstaller build/vision_checker.spec --noconfirm --distpath dist --workpath build/temp
```

> 注意：入口脚本名 `vision_checker.py` 与业务包 `visioncheck` 必须不同，否则 PyInstaller 会解析冲突。

## 版本与产物位置

- 版本号遵循语义化版本：`v0.1.0`、`v0.2.0` …，每个可交付版本对应一个 git tag；
- 源码快照：`releases/vX.Y.Z/source/`
- 产物说明：`releases/vX.Y.Z/bin/BUILD.md`（exe 托管在 **GitHub Release**，含 sha256）
- 变更记录：`CHANGELOG.md`

## 目录结构

```
vision_checker.py          # 唯一入口
src/visioncheck/           # 业务代码
├─ config.py               # 阈值、字段、列名识别
├─ normalize.py            # 归一化
├─ io_loader.py            # 读表 + 表头探测
├─ matcher.py              # 身份匹配
├─ pipeline.py             # 流程编排
├─ report_writer.py        # 报告输出
├─ validators/             # P0 / P1+P3 / P2
└─ ui/                     # 窗口、自绘控件、线程、QSS
docs/                      # 交接文档、开发文档、操作手册
releases/                  # 各版本源码快照与产物说明
tests/                     # pytest + 合成测试数据
build/                     # PyInstaller spec
scripts/                   # 预览、冒烟、Markdown 转 PDF
```

## 测试

```bash
pytest -q          # 57 项，覆盖归一化、规则、匹配、报告结构
```

## 文档

- [交接文档](docs/HANDOVER.md) — 当前进度、技术决策、已知限制
- [开发文档](docs/DEV_GUIDE.md) — 需求映射、模块划分、规则实现
- [操作手册](docs/操作手册.md) — 面向老师的图文说明

## 数据安全

`tests/fixtures/` 仅存放**合成脱敏数据**；真实学生数据一律不入库（`.gitignore` 已屏蔽 `tests/fixtures/real/` 与 `data/`）。程序运行全程离线，不上传任何数据。
