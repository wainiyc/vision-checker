"""发布 GitHub Release 并上传构建产物（使用本机已有的 git 凭据，无需手动输入 token）。

用法：python scripts/publish_release.py v0.1.0
"""
from __future__ import annotations

import json
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO = "wainiyc/vision-checker"
API = "https://api.github.com"
UPLOAD = "https://uploads.github.com"

# Release 资产名必须为 ASCII，中文名会被 GitHub 存成 default.pdf
ASSET_ALIASES = {"操作手册.pdf": "vision_checker_manual_zh.pdf"}
ROOT = Path(__file__).resolve().parents[1]

BODY = """## 视力数据体检助手 v0.1.0

首个可用版本，覆盖 PRD V3.0 全部核心功能。

### 下载

- **vision_checker_v3.exe** — 双击即用，无需安装 Python、无需联网
- **vision_checker_manual_zh.pdf** — 图文操作手册，含界面截图与报告解读

### 校验和

```
{csum}
```

### 功能

- P0 格式校验：视力范围/精度、球镜柱镜 ±20 与两位小数、轴位 0–180 整数、OK镜取值
- P1 逻辑校验：高度近视/远视矛盾、极差视力、散光轴位矛盾（OK镜学生整组豁免）
- P3 批量雷同：连续 5 行及以上双眼 6 个屈光值完全相同
- 身份匹配：学籍号优先，回落姓名拼音 + 性别 + 生日；多重命中不猜测
- P2 纵向对比：视力断崖下跌、近视暴涨、散光暴涨、异常反转
- 报告：保留原表格式，右侧追加 P0/P1/P2/P3 四列，单元格红黄高亮

### 运行要求

- Windows 10 / 11（64 位）
- 未做数字签名，首次运行如遇 SmartScreen 请选择「更多信息 → 仍要运行」
- 首次启动需解压，约 3–5 秒
"""


def _token() -> str:
    result = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True,
        text=True,
        check=True,
    )
    for line in result.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    raise SystemExit("未能从 git 凭据中获取 token")


def _request(method: str, url: str, token: str, data: bytes | None = None,
             content_type: str | None = None) -> dict:
    req = urllib.request.Request(url, method=method, data=data)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "vision-checker-release")
    if content_type:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "ignore")
        raise SystemExit(f"HTTP {exc.code}: {detail}") from exc


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "v0.1.0"
    token = _token()

    exe = ROOT / "dist" / "vision_checker_v3.exe"
    pdf = ROOT / "dist" / "操作手册.pdf"
    for f in (exe, pdf):
        if not f.exists():
            raise SystemExit(f"缺少产物：{f}")

    checksum = subprocess.run(
        ["sha256sum", str(exe)], capture_output=True, text=True, check=True
    ).stdout.split()[0]

    try:
        release = _request("GET", f"{API}/repos/{REPO}/releases/tags/{tag}", token)
        print("已存在 Release，同步正文：", release.get("html_url"))
        release = _request(
            "PATCH", f"{API}/repos/{REPO}/releases/{release['id']}", token,
            data=json.dumps({
                "name": f"{tag} 首个可用版本",
                "body": BODY.format(csum=f"{checksum}  vision_checker_v3.exe"),
            }).encode("utf-8"),
            content_type="application/json",
        )
    except SystemExit:
        payload = json.dumps({
            "tag_name": tag,
            "name": f"{tag} 首个可用版本",
            "body": BODY.format(csum=f"{checksum}  vision_checker_v3.exe"),
            "draft": False,
            "prerelease": False,
        }).encode("utf-8")
        release = _request(
            "POST", f"{API}/repos/{REPO}/releases", token,
            data=payload, content_type="application/json",
        )
        print("已创建 Release：", release.get("html_url"))

    release_id = release["id"]
    existing = {a["name"]: a["id"] for a in release.get("assets", [])}
    upload_base = f"{UPLOAD}/repos/{REPO}/releases/{release_id}/assets"

    for bad in ("default.pdf",):
        if bad in existing:
            _request("DELETE", f"{API}/repos/{REPO}/releases/assets/{existing[bad]}", token)
            existing.pop(bad)
            print("已删除异常命名资产：", bad)

    for path in (exe, pdf):
        asset_name = ASSET_ALIASES.get(path.name, path.name)
        if asset_name in existing:
            print("资产已存在，跳过：", asset_name)
            continue
        query = urllib.parse.urlencode({"name": asset_name})
        data = path.read_bytes()
        asset = _request(
            "POST", f"{upload_base}?{query}", token,
            data=data, content_type="application/octet-stream",
        )
        print(f"已上传 {asset_name}（{len(data) / 1048576:.1f} MB）→ {asset.get('browser_download_url')}")

    print("完成：", release.get("html_url"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
