# 视力数据体检助手 · vision-checker

面向中小学**校医 / 教务老师**的视力数据自查工具：在向国家平台上报前，一键完成「当期格式与逻辑查错」、「批量造假检测」和「跨学期精准匹配与纵向对比」，输出带红黄高亮的 Excel 整改报告。

**单文件 exe、免安装、双击即用、完全离线，学生数据不出本机。**

## 核心能力

| 能力 | 说明 |
| --- | --- |
| P0 格式校验 | 裸眼视力、球镜/柱镜/轴位、OK镜字段的取值范围与精度 |
| P1 逻辑校验 | 高度近视/远视矛盾、极差视力、散光轴位矛盾 |
| P3 批量雷同 | 连续 5 行及以上屈光数据完全一致（批量复制粘贴） |
| 身份匹配 | 姓名拼音 + 性别 + 出生日期；多重命中时不猜测，列入异常清单 |
| P2 纵向对比 | 视力断崖下跌、近视暴涨、散光暴涨、异常反转 |
| 报告输出 | 原表保留格式 + 右侧追加 P0/P1/P2/P3 四列 + 单元格红黄高亮 |

## 快速开始（开发环境）

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python vision_checker.py
```

打包为单文件 exe：

```bash
pyinstaller build/vision_checker.spec
```

## 版本与产物位置

- 版本号遵循语义化版本：`v0.1.0`、`v0.2.0` …，每个可交付版本对应一个 git tag。
- 源码快照：`releases/vX.Y.Z/source/`
- 程序产物：`releases/vX.Y.Z/bin/`（exe 体积较大，托管在 **GitHub Release**，目录内 `BUILD.md` 记录 sha256 与下载链接）
- 变更记录：`CHANGELOG.md`

## 目录结构

```
vision_checker.py          # 唯一入口
src/vision_checker/        # 业务代码（归一化 / 匹配 / 校验 / 报告 / UI）
docs/                      # 交接文档、开发文档、操作手册
releases/                  # 各版本源码快照与产物说明
tests/                     # pytest 单测 + 脱敏样例表
build/                     # PyInstaller spec
```

## 文档

- [交接文档](docs/HANDOVER.md) — 当前进度、技术决策、待办
- [开发文档](docs/DEV_GUIDE.md) — 需求映射、模块划分、规则参数
- [操作手册](docs/操作手册.md) — 面向老师的图文使用说明

## 数据安全

`tests/fixtures/` 仅存放**合成脱敏数据**；真实学生数据一律不入库（`.gitignore` 已屏蔽 `tests/fixtures/real/` 与 `data/`）。程序运行全程离线，不上传任何数据。
