# v0.2.0 构建记录

| 项 | 值 |
| --- | --- |
| 版本 | v0.2.0 |
| 构建日期 | 2026-12-05 |
| 构建环境 | Windows 10 (19044) x64 · Python 3.13.14 · PyInstaller 6.22.3 |
| 可执行文件 | `vision_checker_v3.exe` |
| 文件大小 | 69.0 MB（72,367,691 字节） |
| SHA256 | `e76c897fb834d89428712e88cbf49d33b3aab267effe68bc7191a80b0eb54ab0` |
| 操作手册 | `操作手册.pdf`（635 KB，Release 资产名 `vision_checker_manual_zh.pdf`） |
| 手册 SHA256 | `02ff3b3f5c01b1202b0206103d8eafd2c41be75d2f5b0d0aaf9ac9d60c4e8401` |

## 下载地址

exe 体积超过仓库合理范围，**不入 git**，通过 GitHub Release 分发：

- 发布页：https://github.com/wainiyc/vision-checker/releases/tag/v0.2.0
- exe 资产：`vision_checker_v3.exe`
- 手册资产：`vision_checker_manual_zh.pdf`（GitHub 资产名不支持中文）

## 构建命令

```bash
pip install -r requirements-dev.txt
pyinstaller build/vision_checker.spec --noconfirm --distpath dist --workpath build/temp
python scripts/md2pdf.py docs/操作手册.md "dist/操作手册.pdf"
```

## 构建自检

```bash
dist\vision_checker_v3.exe --selftest
# 0：建库 → 建校 → 导入 → 检测 → 出报告，全链路正常
# 1：依赖缺失或异常
# 2：自检数据被判为 P0 错误
# 3：报告未生成
# 4：密钥包裹/解包不一致
# 5：记录未写入数据库
```

已实测退出码 0；界面启动实测正常。

## 运行依赖（已打包进 exe）

| 包 | 版本范围 | 说明 |
| --- | --- | --- |
| PyQt6 | >= 6.6, < 7 | GUI |
| pandas | >= 2.0, < 3 | DataFrame 容器 |
| openpyxl | >= 3.1, < 4 | .xlsx 读写 |
| pypinyin | >= 0.51, < 1 | 姓名转拼音 |
| xlrd | >= 2.0, < 3 | .xls 读 |
| xlwt | >= 1.3, < 2 | .xls 写 |
| xlutils | >= 2.0, < 3 | .xls 复制保留格式 |
| sqlcipher3 | >= 0.6.5 | SQLCipher 加密 SQLite（含 win_amd64 预编译扩展） |

## 与 v0.1.0 的差异

- 新增加密数据库、登录/恢复码、多学校管理、`.xls` 读写
- 体积从 66.3 MB 增至 69.0 MB（SQLCipher 扩展 + xls 相关库）
- 首次启动需设置密码，数据目录为 `%APPDATA%\VisionChecker\`

## 已知提示

- 未做数字签名，首次运行可能触发 Windows SmartScreen，选择「更多信息 → 仍要运行」。
- onefile 模式首次启动需解压到临时目录，约 3–5 秒。
- 仅支持 64 位 Windows 10/11。
