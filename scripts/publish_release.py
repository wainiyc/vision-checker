"""发布 GitHub Release 并上传构建产物（使用本机 git 凭据，无需手动输入 token）。

用法：python scripts/publish_release.py v0.2.0
正文自动取自 CHANGELOG 中对应版本的段落。
"""
from __future__ import annotations

import hashlib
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
ROOT = Path(__file__).resolve().parents[1]

# GitHub 资产名不支持中文，中文文件名会被存成 default.pdf
ASSET_ALIASES = {"操作手册.pdf": "vision_checker_manual_zh.pdf"}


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


def _release_body(tag: str, checksum: str) -> str:
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    marker = f"## [{tag}]"
    start = changelog.find(marker)
    section = ""
    if start >= 0:
        end = changelog.find("\n## [", start + 1)
        section = changelog[start:end if end > 0 else len(changelog)].strip()

    header = (
        "### 下载\n\n"
        "- **vision_checker_v3.exe** — 双击即用，无需安装 Python、无需联网\n"
        "- **vision_checker_manual_zh.pdf** — 图文操作手册\n\n"
        "### 校验和\n\n"
        "```\n"
        f"{checksum}  vision_checker_v3.exe\n"
        "```\n\n---\n\n"
    )
    return header + section


def main() -> int:
    tag = sys.argv[1] if len(sys.argv) > 1 else "v0.2.0"
    token = _token()

    exe = ROOT / "dist" / "vision_checker_v3.exe"
    pdf = ROOT / "dist" / "操作手册.pdf"
    for path in (exe, pdf):
        if not path.exists():
            raise SystemExit(f"缺少产物：{path}")

    # 注意：Windows 路径含反斜杠时 GNU sha256sum 会在行首加 "\" 转义，故直接用 hashlib
    digest = hashlib.sha256()
    with exe.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    checksum = digest.hexdigest()
    body = _release_body(tag, checksum)

    try:
        release = _request("GET", f"{API}/repos/{REPO}/releases/tags/{tag}", token)
        print("已存在 Release，同步正文：", release.get("html_url"))
        release = _request(
            "PATCH", f"{API}/repos/{REPO}/releases/{release['id']}", token,
            data=json.dumps({"name": f"{tag} 版本发布", "body": body}).encode("utf-8"),
            content_type="application/json",
        )
    except SystemExit:
        payload = json.dumps({
            "tag_name": tag,
            "name": f"{tag} 版本发布",
            "body": body,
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
        print(
            f"已上传 {asset_name}（{len(data) / 1048576:.1f} MB）"
            f"→ {asset.get('browser_download_url')}"
        )

    print("完成：", release.get("html_url"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
