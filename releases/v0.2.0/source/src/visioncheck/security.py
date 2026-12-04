"""密钥与恢复码管理。

设计
----
数据库本身用一把随机的「数据密钥」（64 位十六进制）加密，这把密钥再用两份包裹保存：

1. 用登录密码派生密钥包裹；
2. 用恢复码（24 位数字，6 组 4 位）派生密钥包裹。

于是：
- 改登录密码 → 只重新包裹第 1 份，恢复码继续有效；
- 用恢复码解锁 → 解出数据密钥开库，再把第 1 份换成新密码；
- 重新生成恢复码 → 覆盖第 2 份，旧码立即失效。

包裹算法：PBKDF2-HMAC-SHA256 派生 64 字节（前 32 加密、后 32 认证），
HMAC-SHA256 计数模式生成密钥流做异或，最后 Encrypt-then-MAC 校验。
全部使用标准库，不引入额外加密依赖。
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path

CODE_GROUPS = 6
GROUP_LEN = 4
TOTAL_DIGITS = CODE_GROUPS * GROUP_LEN
KDF_ITERATIONS = 240_000
VAULT_FILE = "vault.json"


# ---------------------------------------------------------------- 恢复码
def generate_code() -> str:
    """生成 24 位纯数字恢复码（无分隔符）。"""
    return "".join(f"{secrets.randbelow(10000):04d}" for _ in range(CODE_GROUPS))


def format_code(code: str) -> str:
    """1234... -> 1234-5678-9012-3456-7890-1234"""
    digits = normalize_code(code)
    if not digits:
        return code or ""
    return "-".join(digits[i:i + GROUP_LEN] for i in range(0, len(digits), GROUP_LEN))


def normalize_code(text: str | None) -> str | None:
    if not text:
        return None
    digits = "".join(ch for ch in str(text) if ch.isdigit())
    if len(digits) != TOTAL_DIGITS:
        return None
    return digits


def mask_code(code: str) -> str:
    digits = normalize_code(code)
    if not digits:
        return ""
    return "-".join(["••••"] * (CODE_GROUPS - 1) + [digits[-GROUP_LEN:]])


# ---------------------------------------------------------------- 包裹算法
def _b64e(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _b64d(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


def _derive(passphrase: str, salt: bytes, iterations: int) -> tuple[bytes, bytes]:
    material = hashlib.pbkdf2_hmac(
        "sha256", passphrase.encode("utf-8"), salt, iterations, dklen=64
    )
    return material[:32], material[32:]


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        out += hmac.new(key, nonce + counter.to_bytes(4, "big"), hashlib.sha256).digest()
        counter += 1
    return bytes(out[:length])


def wrap_secret(secret: bytes, passphrase: str) -> dict:
    salt = os.urandom(16)
    nonce = os.urandom(16)
    enc_key, mac_key = _derive(passphrase, salt, KDF_ITERATIONS)
    stream = _keystream(enc_key, nonce, len(secret))
    cipher = bytes(a ^ b for a, b in zip(secret, stream))
    tag = hmac.new(mac_key, b"v1" + salt + nonce + cipher, hashlib.sha256).digest()
    return {
        "algo": "pbkdf2-sha256+hmac-stream",
        "iterations": KDF_ITERATIONS,
        "salt": _b64e(salt),
        "nonce": _b64e(nonce),
        "ct": _b64e(cipher),
        "tag": _b64e(tag),
    }


def unwrap_secret(blob: dict, passphrase: str) -> bytes | None:
    try:
        salt = _b64d(blob["salt"])
        nonce = _b64d(blob["nonce"])
        cipher = _b64d(blob["ct"])
        tag = _b64d(blob["tag"])
        iterations = int(blob.get("iterations", KDF_ITERATIONS))
    except (KeyError, TypeError, ValueError):
        return None
    enc_key, mac_key = _derive(passphrase, salt, iterations)
    expect = hmac.new(mac_key, b"v1" + salt + nonce + cipher, hashlib.sha256).digest()
    if not hmac.compare_digest(expect, tag):
        return None
    stream = _keystream(enc_key, nonce, len(cipher))
    return bytes(a ^ b for a, b in zip(cipher, stream))


# ---------------------------------------------------------------- 存储
def _now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class VaultError(Exception):
    """密钥文件相关错误，消息可直接展示。"""


class Vault:
    """vault.json 的读写与恢复码生命周期。"""

    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)
        self.path = self.data_dir / VAULT_FILE

    # --- 状态 ---
    def exists(self) -> bool:
        return self.path.exists()

    def load(self) -> dict | None:
        if not self.exists():
            return None
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _save(self, doc: dict) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    # --- 创建 / 解锁 ---
    def create(self, password: str) -> tuple[str, str]:
        """首次创建，返回 (数据密钥, 恢复码明文)。"""
        data_key = secrets.token_hex(32)
        code = generate_code()
        now = _now()
        doc = {
            "version": 1,
            "created_at": now,
            "updated_at": now,
            "note": "本文件与 vision.db 配套，请一起备份；丢失将无法用恢复码解锁。",
            "data_key_password": wrap_secret(data_key.encode("utf-8"), password),
            "recovery": {
                "set_at": now,
                "masked": mask_code(code),
                "wrap": wrap_secret(data_key.encode("utf-8"), code),
            },
        }
        self._save(doc)
        return data_key, code

    def unlock(self, password: str) -> str:
        doc = self.load()
        if not doc:
            raise VaultError("密钥文件缺失，无法解锁数据库")
        raw = unwrap_secret(doc.get("data_key_password", {}), password)
        if raw is None:
            raise VaultError("密码错误")
        return raw.decode("utf-8")

    def unlock_with_recovery(self, code: str) -> str:
        doc = self.load()
        if not doc or not doc.get("recovery"):
            raise VaultError("该数据库未设置恢复码")
        digits = normalize_code(code)
        if not digits:
            raise VaultError("恢复码格式不正确（应为 6 组共 24 位数字）")
        raw = unwrap_secret(doc["recovery"].get("wrap", {}), digits)
        if raw is None:
            raise VaultError("恢复码不正确")
        return raw.decode("utf-8")

    # --- 修改 ---
    def change_password(self, old_password: str, new_password: str) -> None:
        doc = self.load()
        if not doc:
            raise VaultError("密钥文件缺失")
        raw = unwrap_secret(doc.get("data_key_password", {}), old_password)
        if raw is None:
            raise VaultError("当前密码错误")
        doc["data_key_password"] = wrap_secret(raw, new_password)
        doc["updated_at"] = _now()
        self._save(doc)

    def reset_password(self, code: str, new_password: str) -> str:
        doc = self.load()
        if not doc:
            raise VaultError("密钥文件缺失")
        data_key = self.unlock_with_recovery(code)
        doc["data_key_password"] = wrap_secret(data_key.encode("utf-8"), new_password)
        doc["updated_at"] = _now()
        self._save(doc)
        return data_key

    def regenerate_recovery(self, password: str) -> str:
        doc = self.load()
        if not doc:
            raise VaultError("密钥文件缺失")
        raw = unwrap_secret(doc.get("data_key_password", {}), password)
        if raw is None:
            raise VaultError("当前密码错误")
        code = generate_code()
        doc["recovery"] = {
            "set_at": _now(),
            "masked": mask_code(code),
            "wrap": wrap_secret(raw, code),
        }
        doc["updated_at"] = _now()
        self._save(doc)
        return code

    # --- 查询 ---
    def has_recovery(self) -> bool:
        doc = self.load()
        return bool(doc and doc.get("recovery"))

    def recovery_masked(self) -> str:
        doc = self.load()
        if not doc or not doc.get("recovery"):
            return ""
        return doc["recovery"].get("masked", "")

    def created_at(self) -> str:
        doc = self.load()
        return doc.get("created_at", "") if doc else ""
