# 交接文档 HANDOVER

> 目标：任何接手者（或另一个 AI）读完本文即可继续开发，无需回溯历史对话。
> 最后更新：2026-12-05 ｜ 当前版本：v0.2.0

---

## 1. 当前完成度

| 模块 | 状态 | 文件 |
| --- | --- | --- |
| SQLCipher 加密数据库 | ✅ | `db.py` |
| 密钥 / 恢复码 / 改密 | ✅ | `security.py` |
| 学校 / 学期 / 学生 / 记录 | ✅ | `repository.py` |
| 登录、首次设置、恢复码 UI | ✅ | `ui/login_window.py` |
| 学校管理 UI | ✅ | `ui/school_window.py` |
| 检测主窗口（含库选上期） | ✅ | `ui/main_window.py` |
| `.xls` 读 / 写 | ✅ | `io_loader.py`、`xls_writer.py` |
| P0 / P1 / P3 / P2 校验 | ✅ | `validators/` |
| 匹配与冲突拦截 | ✅ | `matcher.py` |
| 报告输出（xlsx / xls） | ✅ | `report_writer.py` |
| 打包与自检 | ✅ | `build/vision_checker.spec` |
| 操作手册 / 文档 | ✅ | `docs/` |

**整体进度：v0.2.0 全部交付项完成，81 项测试通过。**

## 2. 已实现功能

**安全与账户**

- SQLCipher 4.5.2（`sqlcipher3` 0.6.5 wheel）加密整库，`PRAGMA key` 解锁
- 随机数据密钥（`secrets.token_hex(32)`）加密数据库；密码与恢复码各自用 PBKDF2-HMAC-SHA256（24 万轮）+ HMAC-SHA256 流加密 + Encrypt-then-MAC 包裹，存 `vault.json`
- 首次设置密码 ≥8 位 → 生成 24 位（6 组 4 位）数字恢复码 → 强制勾选已保存
- 登录错 5 次延迟 30 秒；忘记密码可用恢复码重设；变更密码需旧密码，恢复码不受影响
- 重新生成恢复码后旧码立即失效

**数据层**

- 六张表：`schools / terms / students / records / reports / meta`
- 学生去重键：`id:<学籍号>` → `tri:<拼音>|<性别>|<生日>` → `name:<拼音>|<性别>|<生日>` → `row:<行号>`
- 同学期重复导入覆盖旧记录；同学期不同批次的学生按身份键合并
- `load_term_table()` 把库中记录还原成 `LoadedTable`，供匹配与 P2 使用
- 连接设置 `check_same_thread=False`，允许检测线程写入

**检测**

- 表头自动探测（前 10 行关键词打分，兼容 2 行标题）
- P0 格式 9 条、P1 逻辑 4 条（OK镜整组豁免、视力 9 跳过）、P3 批量雷同、P2 纵向 4 条
- 匹配：学籍号优先 → 三元组；多重命中拦截不猜

**报告**

- `.xlsx`：复制原文件 + openpyxl 追加 4 列 + 红黄高亮
- `.xls`：`xlutils.copy` 复制原簿保留格式，`xlwt` 追加列，命名色高亮（rose / light_yellow）
- 报告格式跟随源文件后缀；同名自动加 `(2)`

## 3. 架构与文件结构

```
vision_checker.py                 AppController + 入口 + --selftest
src/visioncheck/
├─ config.py                      阈值、字段、列名识别、Issue/LoadedTable
├─ normalize.py                   归一化（纯函数）
├─ security.py                    Vault：包裹、恢复码、改密
├─ db.py                          SQLCipher 连接、schema、迁移、数据目录
├─ repository.py                  学校/学期/学生/记录/报告 DAO
├─ io_loader.py                   .xlsx/.xls 统一读表
├─ matcher.py                     身份匹配
├─ pipeline.py                    run_check 编排（可带 repo 入库）
├─ report_writer.py               xlsx 报告 + xls 分流
├─ xls_writer.py                  xls 报告（xlutils + xlwt）
├─ validators/{p0_format,p1_logic,p2_longitudinal}.py
└─ ui/
   ├─ base_window.py              无边框窗口基类（阴影/拖动/最大化）
   ├─ login_window.py             登录、恢复码弹窗、改密
   ├─ school_window.py            学校列表、新建、清空、删除
   ├─ main_window.py              检测主窗口
   ├─ widgets.py                  TitleBar/Toggle/FileCard/HistoryCard/Overlay
   ├─ worker.py                   CheckWorker
   └─ style.py                    全部 QSS
tests/                            81 项 pytest + 合成 fixtures
build/vision_checker.spec         打包配置
scripts/                          preview / smoke / md2pdf / publish_release
```

**启动链路**：`AppController.show_login()` → 解锁后建 `Database` → `SchoolWindow` → `MainWindow`；「返回学校列表」隐藏主窗，「锁定」关闭数据库回到登录。

**依赖方向**：`ui → pipeline → (repository, validators, report_writer) → (db, security, config, normalize)`。校验器不依赖 Qt 与数据库，可独立测试。

## 4. 关键技术决策

| # | 决策 | 理由 |
| --- | --- | --- |
| 1 | 用 `sqlcipher3` 而非 ctypes 调 DLL | PyPI 有 cp311/cp313 的 win_amd64 wheel，零编译；ctypes 方案虽可行但需自管 DLL 生命周期 |
| 2 | 密钥分层（数据密钥 + 双包裹） | SQLCipher 一库一钥，密码和恢复码要各自能开库，只能包裹同一把数据密钥 |
| 3 | 包裹用标准库实现 | 不引入 cryptography 依赖，打包体积不增加；PBKDF2 24 万轮 + EtM |
| 4 | `.xls` 用 xlutils 复制而非重建 | 保留原表字体、列宽、表头样式；xlwt 不支持 0x40 以上自定义色索引，改用命名色 |
| 5 | 包名 `visioncheck` 与入口 `vision_checker.py` 区分 | 同名会让 PyInstaller 把包解析成入口脚本 |
| 6 | 学生身份多级键 | 学籍号优先，缺失才用三元组，全缺用行号避免误合并 |
| 7 | `check_same_thread=False` | 检测在 QThread 执行，需写库；主线程仅在检测前后读，无并发写冲突 |
| 8 | P2 不做时间折算 | 阈值本身是半年口径 |
| 9 | 全流程离线 | 学生视力属敏感个人信息 |

## 5. 依赖与运行环境

- 开发：Windows 10/11，Python 3.10+（实测 3.13.14）
- 运行：PyQt6、pandas、openpyxl、pypinyin、xlrd、xlwt、xlutils、**sqlcipher3**
- 用户端：Windows x64，无需 Python
- 数据目录：`%APPDATA%\VisionChecker\`（`vision.db` + `vault.json`），可用 `VISIONCHECKER_HOME` 覆盖（测试用）

## 6. 构建 / 运行 / 测试命令

```bash
pip install -r requirements-dev.txt

python vision_checker.py                       # 开发运行
python vision_checker.py --selftest            # 建库→建校→导入→检测→出报告
pytest -q                                      # 81 项
python scripts/preview_v2.py                   # 界面截图
python scripts/smoke_v2.py                     # 端到端冒烟
pyinstaller build/vision_checker.spec --noconfirm --distpath dist --workpath build/temp
python scripts/md2pdf.py docs/操作手册.md "dist/操作手册.pdf"
```

## 7. PRD 歧义的确认结果

2026-12-04 与用户逐条确认：

| # | 问题 | 结论 |
| --- | --- | --- |
| 1 | 填 9 如何参与判定 | 9 为 P0 合法值；跳过 P1 与 P2 |
| 2 | 批量雷同比哪些字段 | 仅双眼 S/C/A 六值 |
| 3 | P1 排除 OK镜的范围 | 整组跳过 |
| 4 | 同音不同字 | 优先学籍号，冲突时保守拦截 |

2026-12-05 追加确认：

| # | 问题 | 结论 |
| --- | --- | --- |
| 5 | 库中存什么 | 学生数据入库，支持跨学期直接从库选上期 |
| 6 | `.xls` 报告格式 | 必须输出 `.xls`，保留原格式 |
| 7 | 加密方式 | 必须 SQLCipher 整库加密 |
| 8 | 删除学校 | 有数据时禁止删除，需先清空 |

## 8. 已知问题与待办

**已知限制**

1. `.xls` 上限 65536 行 / 256 列，超出会提示改用 `.xlsx`
2. `.xls` 报告的追加列使用命名色（rose / light_yellow），与 `.xlsx` 的 RGB 值略有差异
3. `.xls` 不支持条件格式、图片、数据透视的保留（视力表通常没有）
4. 同音姓名同性别同生日仍会被判冲突并跳过对比
5. 从库读取的上期数据只参与匹配与 P2，不生成上期报告（无原始文件）
6. 报告默认输出到本期源文件所在目录，库中数据无法反向生成源文件
7. 数据库无自动备份，建议在 `%APPDATA%\VisionChecker\` 手动复制 `vision.db` + `vault.json`
8. exe 未签名，首次运行可能触发 SmartScreen

**待办**

- 自动备份（登录时增量复制加密库）
- 学期管理（删除单个学期、重命名）
- 学生跨学期档案视图（某人历年视力曲线）
- 报告内增加汇总工作表
- 恢复码改为可选（部分用户嫌繁琐）

## 9. 下一步建议

1. 用真实学校数据验证导入去重：同名同生日、学籍号缺失两种极端情况
2. 若 `.xls` 报告样式偏差被反馈，可尝试 `set_colour_RGB` 用 8–63 区间索引（需评估原表调色板冲突）
3. 库体积随学期增长，若超过数百 MB 可考虑按学年分库

## 10. 版本索引

| 版本 | 日期 | tag | 提交 | 源码 | 产物 | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| v0.2.0 | 2026-12-05 | `v0.2.0` | 见 CHANGELOG | `releases/v0.2.0/source/` | `releases/v0.2.0/bin/BUILD.md` | 加密数据库 + 登录 + 多学校 + .xls |
| v0.1.0 | 2026-12-05 | `v0.1.0` | `9501829` | `releases/v0.1.0/source/` | `releases/v0.1.0/bin/BUILD.md` | 首个可用版本 |
