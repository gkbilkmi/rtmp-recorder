# -*- mode: python ; coding: utf-8 -*-
import os

project_dir = os.path.abspath(SPECPATH)
icon_file = os.path.join(project_dir, "assets", "icon.ico")
manifest_file = os.path.join(project_dir, "app.manifest")
version_file = os.path.join(project_dir, "VERSION")

datas = []
if os.path.isfile(icon_file):
    datas.append((icon_file, "assets"))
if os.path.isfile(version_file):
    datas.append((version_file, "."))

a = Analysis(
    [os.path.join(project_dir, "rtmp_recorder_app.py")],
    pathex=[project_dir],
    binaries=[],
    datas=datas,
    hiddenimports=["sv_ttk"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name="rtmp_recorder_app",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=icon_file if os.path.isfile(icon_file) else None,
    manifest=manifest_file if os.path.isfile(manifest_file) else None,
)
