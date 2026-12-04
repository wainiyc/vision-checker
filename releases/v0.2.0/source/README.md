# 视力数据体检助手 · vision-checker

面向中小学**校医 / 教务老师**的视力数据自查工具：在向国家平台上报前，一键完成「当期格式与逻辑查错」、「批量造假检测」和「跨学期精准匹配与纵向对比」，输出带红黄高亮的 Excel 整改报告。

**单文件 exe、免安装、双击即用、完全离线。数据库用 SQLCipher 整库加密，密码不进磁盘。**

![登录](docs/images/ui-login.png)

## 核心能力

| 能力 | 说明 |
| --- | --- |
| 加密存储 | SQLCipher 整库加密，密码与恢复码双通道解锁，改密码不重加密数据 |
| 多学校 | 同一台电脑管理多所学校，数据互不影响，可清空或删除 |
| 数据入库 | 本期导入即入库，下学期直接从库选上期，不必再翻找文件 |
| P0 格式校验 | 裸眼视力、球镜/柱镜/轴位、OK镜的取值范围与精度 |
| P1 逻辑校验 | 高度近视/远视矛盾、极差视力、散光轴位矛盾（OK镜学生豁免） |
| P3 批量雷同 | 连续 5 行及以上双眼 6 个屈光值完全相同 |
| 身份匹配 | 学籍号优先，回落 姓名拼音 + 性别 + 出生日期；多重命中不猜测 |
| P2 纵向对比 | 视力断崖下跌、近视暴涨、散光暴涨、异常反转 |
| 报告输出 | `.xlsx` / `.xls` 均保留原表格式，右侧追加四列 + 单元格红黄高亮 |

## 直接使用（老师）

1. 下载 `vision_checker_v3.exe`（见 Releases），双击运行；
2. 首次使用设置登录密码（≥8 位），**保存好 24 位恢复码**；
3. 登录后新建学校 → 进入 → 选择本学期表格 → 开始检测。

详细图文见 [操作手册](docs/操作手册.md)（PDF 随 Release 提供）。

> 数据位置：`%APPDATA%\VisionChecker\`（`vision.db` + `vault.json`）。
> 备份时**两个文件必须一起复制**，缺一不可解锁。

## 快速开始（开发）

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python vision_checker.py
```

自检与打包：

```bash
python vision_checker.py --selftest     # 建库→建校→导入→检测→出报告
pyinstaller build/vision_checker.spec --noconfirm --distpath dist --workpath build/temp
```

> 注意：入口脚本名 `vision_checker.py` 与业务包 `visioncheck` 必须不同，否则 PyInstaller 会解析冲突。

## 版本与产物位置

- 语义化版本：`v0.1.0`、`v0.2.0` …，每个可交付版本对应一个 git tag；
- 源码快照：`releases/vX.Y.Z/source/`
- 产物说明：`releases/vX.Y.Z/bin/BUILD.md`（exe 托管在 **GitHub Release**，含 sha256）
- 变更记录：`CHANGELOG.md`

## 目录结构

```
vision_checker.py          # 入口：AppController + --selftest
src/visioncheck/
├─ config.py               # 阈值、字段、列名识别
├─ normalize.py            # 归一化
├─ security.py             # 密钥包裹 / 恢复码
├─ db.py                   # SQLCipher 连接与 schema
├─ repository.py           # 学校 / 学期 / 学生 / 记录
├─ io_loader.py            # .xlsx / .xls 读表
├─ matcher.py              # 身份匹配
├─ pipeline.py             # 流程编排
├─ report_writer.py        # .xlsx 报告
├─ xls_writer.py           # .xls 报告
├─ validators/             # P0 / P1+P3 / P2
└─ ui/                     # 窗口、控件、线程、QSS
docs/                      # 交接文档、开发文档、操作手册、截图
releases/                  # 各版本源码快照与产物说明
tests/                     # 81 项 pytest + 合成数据
build/                     # PyInstaller spec
scripts/                   # 预览、冒烟、Markdown 转 PDF、发布脚本
```

## 测试

```bash
pytest -q          # 81 项：归一化、密钥、数据库、仓储、xls、规则、流水线
```

## 文档

- [交接文档](docs/HANDOVER.md) — 进度、架构、数据模型、已知限制
- [开发文档](docs/DEV_GUIDE.md) — 需求映射、密钥设计、规则实现
- [操作手册](docs/操作手册.md) — 面向老师的图文说明

## 数据安全

- 数据库为 SQLCipher 密文，文件头不是 `SQLite format 3`，无密码无法读取；
- 密码不落盘，只存包裹后的数据密钥；
- 程序全程离线，不上传任何数据；
- `tests/fixtures/` 仅含合成数据，真实学生数据不入库（`.gitignore` 已屏蔽）。
