# 开发文档 DEV_GUIDE

> 整体设计说明：需求映射、技术栈、模块划分、核心数据结构与流程、测试与部署。
> 最后更新：2026-12-05 ｜ 对应 PRD：V3.0 + 加密库扩展 ｜ 当前版本：v0.2.0

---

## 1. 需求映射

| 需求 | 落地模块 | 说明 |
| --- | --- | --- |
| 3.x 界面交互 | `ui/main_window.py`、`ui/widgets.py`、`ui/style.py` | 无边框、双卡片、Toggle、渐变按钮、进度条、遮罩弹窗 |
| 3.x 多线程 | `ui/worker.py` | `CheckWorker(QThread)` |
| 4.1 归一化 | `normalize.py` | 拼音姓名、日期六格式+序列号、性别、NFKC、Decimal |
| 4.2 匹配与冲突 | `matcher.py` | 学籍号优先 → 三元组；多重命中拦截 |
| 4.3 P0 / P1 / P3 | `validators/p0_format.py`、`p1_logic.py` | 9 条格式 + 4 条矛盾 + 批量雷同 |
| 4.3 P2 | `validators/p2_longitudinal.py` | 4 条趋势 |
| 5.1 报告 | `report_writer.py`、`xls_writer.py` | xlsx / xls 双通道 |
| 5.2 容错 | `io_loader.py`、`ui/*` | `LoadError` → 弹窗 |
| 加密数据库 | `db.py`、`security.py` | SQLCipher + 密钥包裹 |
| 登录 / 恢复码 | `ui/login_window.py` | 首设密码、恢复码展示、重置 |
| 多学校 | `ui/school_window.py`、`repository.py` | 增删查、清空、有数据禁删 |
| 数据入库 | `repository.py`、`pipeline.py` | 学期导入、从库选上期 |
| `.xls` 支持 | `io_loader.py`、`xls_writer.py` | xlrd 读、xlutils + xlwt 写 |

## 2. 技术栈

| 层 | 选型 | 理由 |
| --- | --- | --- |
| GUI | PyQt6 + QSS | 无边框与自绘控件支持好 |
| 数据容器 | pandas | 仅作 DataFrame 容器 |
| Excel 读 | openpyxl（xlsx）/ xlrd（xls） | 分别对应两种格式 |
| Excel 写 | openpyxl（xlsx）/ xlutils+xlwt（xls） | 都要保留原表格式 |
| 数据库 | SQLCipher（`sqlcipher3`） | 整库加密，Windows 有预编译 wheel |
| 密钥包裹 | 标准库 PBKDF2 + HMAC 流加密 | 零额外依赖，打包体积不变 |
| 打包 | PyInstaller | onefile + windowed |
| PDF | Qt `QTextDocument + QPdfWriter` | 零依赖，中文正常 |

## 3. 模块划分

| 模块 | 职责 | 主要接口 |
| --- | --- | --- |
| `config.py` | 阈值、字段、列名识别、`Issue`/`LoadedTable` | `classify_column`、`map_columns` |
| `normalize.py` | 字段标准化，失败返回 `None` | `name_key`、`normalize_date`、`to_decimal` |
| `security.py` | 密钥包裹与恢复码 | `Vault.create/unlock/unlock_with_recovery/change_password/reset_password/regenerate_recovery` |
| `db.py` | SQLCipher 连接、schema、数据目录 | `Database`、`data_dir()`、`db_path()` |
| `repository.py` | DAO | `add_school`、`import_term`、`load_term_table`、`clear_school_data`、`delete_school` |
| `io_loader.py` | 统一读表 | `load_table` → `LoadedTable` |
| `matcher.py` | 匹配与冲突 | `match_tables` → `MatchResult` |
| `pipeline.py` | 编排 | `run_check(...)` → `CheckOutcome` |
| `report_writer.py` | xlsx 报告 + 分流 | `write_report`、`build_output_path`、`summarize` |
| `xls_writer.py` | xls 报告 | `write_xls_report` |
| `ui/base_window.py` | 无边框窗口基类 | `FramelessWindow` |
| `ui/login_window.py` | 登录 / 恢复码 / 改密 | `LoginWindow`、`RecoveryDialog`、`ChangePasswordDialog` |
| `ui/school_window.py` | 学校管理 | `SchoolWindow`、`SchoolDialog`、`ConfirmByNameDialog` |
| `ui/main_window.py` | 检测主窗 | `MainWindow`、`default_term_label` |

## 4. 数据库设计

```sql
schools(id, name UNIQUE COLLATE NOCASE, stage, note, created_at)
terms(id, school_id→schools, label, source_file, imported_at, row_count, UNIQUE(school_id,label))
students(id, school_id, sid, name, pinyin, gender, birth, identity_key, UNIQUE(school_id,identity_key))
records(id, term_id, student_id, class_name,
        va_l, va_r, s_l, c_l, a_l, s_r, c_r, a_r, ok_mirror, raw_json,
        UNIQUE(term_id, student_id))
reports(id, term_id, school_id, path, p0, p1, p2, p3, created_at)
meta(key, value)   -- schema_version
```

**identity_key 生成顺序**（`repository.build_identity_key`）

1. `id:<学籍号>` — 有学籍号
2. `tri:<拼音>|<性别>|<生日>` — 三者齐全
3. `name:<拼音>|<性别>|<生日>` — 仅有姓名
4. `row:<行号>` — 兜底，不与他人合并

**导入语义**：同校同学期 → 删除该学期旧 `records` 后重写；学生按 identity_key upsert，不产生重复学生。

**类型处理**：视力/屈光以 REAL 存储（便于 P2 比较），`raw_json` 保留原始文本（"看不清"等），`ok_mirror` 存"是/否"。

## 5. 密钥设计

```
随机数据密钥 MK (64 hex)
 ├── wrap(MK, 密码→PBKDF2(24万)→KEK)  ← vault.json.data_key_password
 └── wrap(MK, 恢复码→PBKDF2(24万)→KEK) ← vault.json.recovery.wrap

SQLCipher: PRAGMA key = MK
```

- 包裹：PBKDF2-HMAC-SHA256 派生 64 字节（32 加密 + 32 认证），HMAC-SHA256 计数流异或，`Encrypt-then-MAC` 校验
- 改密码只重写第 1 份包裹；恢复码重设只重写第 1 份；重新生成恢复码只重写第 2 份
- `vault.json` 与 `vision.db` 必须成对存在，缺一不可解锁

## 6. 核心流程

```
启动
 ├─ vault.json 不存在 → 设置密码 → 生成恢复码（强制确认）→ 进入
 └─ 存在 → 输入密码 → 解出 MK → Database(MK)
        ↓
   SchoolWindow（列表 / 新建 / 清空 / 删除）
        ↓ 进入
   MainWindow
        ↓ CheckWorker(QThread)
   load_table（xlsx 或 xls）
        ↓
   repo.import_term（写入本期学期）
        ↓
   P0 → P1 → P3
        ↓
   [上期：history_term_id 或文件] → match_tables → P2
        ↓
   write_report（xlsx 或 xls）→ repo.add_report
        ↓
   ResultOverlay
```

## 7. 校验规则实现细节

**P0**：空 → 非数字 → 特殊值（视力 9 放行）→ 范围 → 小数位。小数位用 `Decimal.normalize().as_tuple().exponent` 判断。

**P1**：入口检查 OK镜=是 直接返回；视力为 9 时 `va_ok=False` 跳过矛盾判断；全部 Decimal 闭区间比较。

**P3**：六元组 `tuple[Decimal|None]` 连续扫描；全 None 不算雷同；`Decimal("2.0")==Decimal("2.00")` 天然兼容精度差异。

**P2**：视力 `上期-本期 ≥ 0.4`；球镜 `上期-本期 ≥ 1.50`；散光 `|本期|-|上期| ≥ 1.00`；反转要求上期 ≤ -3.00、本期 > -0.50、本期非 OK镜。

## 8. 报告格式

- 文件名：`【检测报告】_<原名>_<YYYYMMDD>.<源后缀>`
- 追加列：`P0_格式错误 | P1_逻辑可疑 | P2_同比异常 | P3_批量雷同`
- xlsx：表头浅绿底 `FFE4F2EE`；P0 `FFF2CCCC`，其余 `FFFFF2CC`；先黄后红保证 P0 优先
- xls：表头 `light_green` 加粗边框；P0 `rose`，其余 `light_yellow`；列宽 46
- 同一行同级多条用「；」连接并去重

## 9. 测试与部署

**81 项 pytest**

| 文件 | 覆盖 |
| --- | --- |
| `test_normalize.py` | 日期 12 种、拼音、性别、OK镜、数值、小数位 |
| `test_security.py` | 包裹往返、创建/解锁、恢复码、改密、重置、重新生成 |
| `test_db.py` | 建库写入重开、错密钥拒绝、文件头非明文、表结构 |
| `test_repository.py` | 建校去重、导入、覆盖、禁删、清空、跨学期身份合并 |
| `test_xls.py` | xls 读取、报告列结构、高亮、表头样式保留 |
| `test_pipeline.py` | 合规零误报、P2 三类、P3、P1 四类、多行标题、脏数据、冲突 |
| `test_pipeline_db.py` | 入库检测、从库取上期、无库模式 |

**构建**

```bash
pyinstaller build/vision_checker.spec --noconfirm --distpath dist --workpath build/temp
python scripts/md2pdf.py docs/操作手册.md "dist/操作手册.pdf"
```

**打包三个坑**

1. 入口脚本名必须与业务包名不同（`vision_checker.py` vs `visioncheck`）
2. `hiddenimports` 必须包含 `sqlcipher3`、`sqlcipher3.dbapi2`、`xlwt`、`xlutils`、`xlutils.copy`、`xlrd`
3. `.xls` 写入依赖 `xlutils.copy` 动态导入 `xlwt`，漏了会在运行时才报错
