# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：单文件、无控制台窗口。

构建命令：
    pyinstaller build/vision_checker.spec --noconfirm --distpath dist --workpath build/temp
"""
import os

_spec = os.path.abspath(SPECPATH)
SPEC_DIR = _spec if os.path.isdir(_spec) else os.path.dirname(_spec)
ROOT = os.path.dirname(SPEC_DIR)

a = Analysis(
    [os.path.join(ROOT, "vision_checker.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=[],
    datas=[],
    hiddenimports=["sqlcipher3", "sqlcipher3.dbapi2", "xlwt", "xlutils", "xlutils.copy", "xlrd"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "scipy",
        "IPython",
        "jupyter",
        "pytest",
        "PyQt6.QtWebEngineCore",
        "PyQt6.QtMultimedia",
        "PyQt6.QtQml",
        "PyQt6.QtQuick",
        "PyQt6.Qt3DCore",
        "PyQt6.QtBluetooth",
        "PyQt6.QtDesigner",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="vision_checker_v3",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
