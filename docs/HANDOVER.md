# 交接文档 HANDOVER

> 目标：任何接手者（或另一个 AI）读完本文即可继续开发，无需回溯历史对话。
> 最后更新：2026-12-04 ｜ 当前版本：v0.1.0（开发中）

---

## 1. 当前完成度

| 阶段 | 状态 | 说明 |
| --- | --- | --- |
| 仓库与骨架 | ✅ 完成 | 目录结构、git、`.gitignore`、依赖清单、文档骨架 |
| 数据归一化与加载 | ⬜ 未开始 | `src/vision_checker/normalize.py`、`io_loader.py` |
| P0 / P1 / P3 校验 | ⬜ 未开始 | `validators/` |
| 匹配引擎与冲突拦截 | ⬜ 未开始 | `matcher.py` |
| P2 纵向对比 | ⬜ 未开始 | `validators/p2_longitudinal.py` |
| 报告渲染（追加列 + 高亮） | ⬜ 未开始 | `report_writer.py` |
| UI 与多线程 | ⬜ 未开始 | `ui/` |
| 打包 exe | ⬜ 未开始 | `build/vision_checker.spec` |
| 操作手册 | ⬜ 骨架 | `docs/操作手册.md` 待补截图 |

**整体进度：约 5%（仅工程骨架）。**

## 2. 已实现功能

无业务功能。当前仓库可 `git clone` 后按 README 建立虚拟环境，但 `vision_checker.py` 尚未创建，直接运行会报 `No such file`。

## 3. 架构与文件结构

```
vision-checker/
├─ vision_checker.py              # 入口：QApplication + MainWindow（待创建）
├─ requirements.txt               # 运行依赖
├─ requirements-dev.txt           # 构建/测试依赖
├─ src/vision_checker/
│   ├─ config.py                  # 阈值常量、列名别名表、错误等级枚举（待创建）
│   ├─ io_loader.py               # 读表、表头定位、异常兜底（待创建）
│   ├─ normalize.py               # 姓名/日期/性别/NFKC 归一化（待创建）
│   ├─ matcher.py                 # 匹配键生成、一对一匹配、冲突检测（待创建）
│   ├─ validators/
│   │   ├─ p0_format.py           # 格式红线（待创建）
│   │   ├─ p1_logic.py            # 逻辑矛盾 + 批量雷同（待创建）
│   │   └─ p2_longitudinal.py     # 跨学期趋势（待创建）
│   ├─ report_writer.py           # openpyxl 追加列 + 条件高亮（待创建）
│   └─ ui/
│       ├─ main_window.py         # 无边框主窗口、双卡片、开关（待创建）
│       ├─ widgets.py             # 圆角卡片、Toggle、渐变按钮（待创建）
│       ├─ worker.py              # QThread 工作线程 + 信号（待创建）
│       └─ style.qss              # 蓝绿渐变主题（待创建）
├─ docs/                          # 本文档 + DEV_GUIDE + 操作手册
├─ releases/vX.Y.Z/{source,bin}/  # 版本快照
├─ tests/                         # pytest + fixtures（合成数据）
└─ build/vision_checker.spec      # PyInstaller 配置（待创建）
```

**分层原则**：UI 层只依赖 `worker` 暴露的信号；`worker` 编排 `io_loader → normalize → validators → matcher → p2 → report_writer`；校验函数全部是**纯函数**（输入 DataFrame / 记录，输出 issue 列表），便于单元测试，不依赖 Qt。

## 4. 关键技术决策

| # | 决策 | 理由 |
| --- | --- | --- |
| 1 | **源码模块化，交付物仍是单文件 exe** | PRD 的「单文件」指免安装形态。全套逻辑约 2000 行，塞进单个 `.py` 无法维护。`vision_checker.py` 作为唯一入口，PyInstaller `--onefile` 打包，用户体验不变 |
| 2 | **P3 使用独立列** | PRD 5.1 明确要求 `P3_批量雷同` 列，而 4.3 把雷同归在 P1 级。落地为：判定归 P1 家族，**独立写 P3 列 + 黄色高亮**，统计面板把 P3 计入「造假检测」计数 |
| 3 | **exe 走 GitHub Release** | PyQt6 onefile 约 40–60MB，接近 GitHub 单文件上限，且会让仓库迅速膨胀。`releases/*/bin/*.exe` 已被 `.gitignore` 屏蔽，目录内只放 `BUILD.md`（下载链接 + sha256 + 构建命令） |
| 4 | **匹配键 = 姓名全拼 + 性别 + 生日** | 学籍号常缺失/格式不一，默认不用；UI 提供「学籍号优先匹配」开关，开启后学籍号命中优先于三元组 |
| 5 | **匹配多重命中绝不取第一条** | 这是 PRD 的核心防错行诉求。命中 ≥2 条即整体排除该键，写入异常清单，不参与 P2 计算 |
| 6 | **纵向对比不做「半年」折算** | 阈值（0.4 / 1.50D / 1.00D）本身就是半年口径。若两表实际间隔差异大（如隔一年），只提示不折算，避免引入错误假设 |
| 7 | **操作手册先 Markdown 后转 PDF** | 避免 `reportlab` 内嵌中文字体的额外复杂度，手册可随版本用文本 diff 维护 |
| 8 | **全流程离线** | 学生视力属敏感个人信息，程序无任何网络请求 |

## 5. 依赖与运行环境

- **开发**：Windows 10/11，Python 3.10+（推荐 3.11），见 `requirements-dev.txt`
- **用户端**：Windows 10/11 x64，无需安装 Python，双击 exe
- **运行依赖**：PyQt6、pandas、openpyxl、pypinyin、xlrd（读旧版 `.xls`）
- **打包**：PyInstaller，`--onefile --windowed --noconsole`

## 6. 构建 / 运行 / 测试命令

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements-dev.txt

python vision_checker.py                    # 开发运行
pytest -q                                   # 单元测试
pyinstaller build/vision_checker.spec       # 打包，产物在 dist/
```

## 7. 已知问题与待确认

以下为 PRD 中的歧义或实现风险，**动手写代码前需与用户确认**：

1. **「裸眼视力低于 3.0 必须填 9」** —— 与「数值在 3.0–5.3 之间」自相矛盾。国家平台惯例是「无法测量记 9」。需确认：是「<3.0 一律记 9」还是「无法检测记 9、其余按实际值」？
2. **批量雷同的「6 个屈光数据」** —— 指 S/C/A × 双眼（不含裸眼视力）。需确认是否也要求裸眼视力一致。
3. **P1「排除 OK镜」的范围** —— 是整组 P1 规则都跳过 OK镜=是 的学生，还是仅跳过「高度近视矛盾」？
4. **拼音匹配的同音风险** —— 「张伟 / 张玮」都会归一为 `zhangwei`，若性别生日相同会被判为匹配冲突。当前策略是保守拦截（列入异常、不对比），符合「宁可不报」原则，但会漏对比。是否接受？
5. **表头行位置** —— 校医表格常有 1–3 行标题/说明。计划自动探测（在前 10 行中寻找含「姓名」「视力」等关键词的行），探测失败则报错而不是猜。
6. **报告日期** —— 输出文件名中的日期取**运行当天**（非数据日期）。

## 8. 下一步建议

1. 先确认上面 6 个歧义点（尤其第 1 条，直接影响 P0 判定）。
2. 按 `config.py → io_loader → normalize → p0 → p1 → report_writer` 顺序推进，每步用合成 fixture 覆盖测试。
3. 引擎跑通后再做 UI，UI 只做「调用 + 展示」，避免界面与逻辑耦合返工。
4. v0.1.0 交付前用三类数据回归：正规数据（应零误报）、造假数据（应命中 P1/P3）、乱码/合并表头（应弹窗不崩溃）。

## 9. 版本索引

| 版本 | 日期 | tag | 提交 | 源码 | 产物 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| v0.1.0 | 开发中 | - | - | `releases/v0.1.0/source/` | `releases/v0.1.0/bin/BUILD.md` | 首个可用版本 |

> 基线提交：`chore: 初始化项目仓库并推送`
