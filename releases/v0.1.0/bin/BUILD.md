# v0.1.0 构建记录

| 项 | 值 |
| --- | --- |
| 版本 | v0.1.0 |
| 构建日期 | 2026-12-05 |
| 构建环境 | Windows 10 (19044) x64 · Python 3.13.14 · PyInstaller 6.22.3 |
| 可执行文件 | `vision_checker_v3.exe` |
| 文件大小 | 66.3 MB（69,559,982 字节） |
| SHA256 | `c1143b9ef9939aacfbfbbfb8732332343c584dff4c2f9bf957ad346d23091d48` |
| 操作手册 | `操作手册.pdf`（456 KB，Release 资产名 `vision_checker_manual_zh.pdf`） |
| 手册 SHA256 | `9578806c5a91b53c4eb4f09cb621ed8b27e822616b7746f67cd37e8d110a9967` |

## 下载地址

exe 体积超过仓库合理范围，**不入 git**，通过 GitHub Release 分发：

- 发布页：https://github.com/wainiyc/vision-checker/releases/tag/v0.1.0
- exe 资产：`vision_checker_v3.exe`
- 手册资产：`vision_checker_manual_zh.pdf`（GitHub 资产名不支持中文，故用 ASCII 名）

## 构建命令

```bash
pip install -r requirements-dev.txt
pyinstaller build/vision_checker.spec --noconfirm --distpath dist --workpath build/temp
python scripts/md2pdf.py docs/操作手册.md "dist/操作手册.pdf"
```

## 构建自检

```bash
dist\vision_checker_v3.exe --selftest
# 退出码 0：临时生成一张表，跑完 P0/P1/P3 → 出报告，全链路正常
# 退出码 1：依赖缺失或异常；2：自检数据被判为 P0 错误；3：报告未生成
```

已实测退出码为 0。

## 运行依赖（已打包进 exe）

| 包 | 版本范围 |
| --- | --- |
| PyQt6 | >= 6.6, < 7 |
| pandas | >= 2.0, < 3 |
| openpyxl | >= 3.1, < 4 |
| pypinyin | >= 0.51, < 1 |

## 已知提示

- 未做数字签名，首次运行可能触发 Windows SmartScreen，选择「更多信息 → 仍要运行」。
- onefile 模式首次启动需解压到临时目录，约 3–5 秒，之后更快。
- 仅支持 64 位 Windows 10/11。
