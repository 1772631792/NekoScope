"""打包为分开的 Windows 程序目录：python build_fast.py

产物：
  dist/NekoScope/NekoScope.exe                     启动快，不解压临时目录
  dist/NekoScope/Create_Desktop_Shortcut.cmd     双击后在桌面建立快捷方式
  dist/NekoScope_v{version}_win64_onedir.zip     发布包

依赖：pip install pyinstaller
"""

from __future__ import annotations

import subprocess
import zipfile

from build_common import (
    APP_NAME,
    DIST,
    ENTRY,
    ROOT,
    VERSION,
    base_build_command,
    ensure_pyinstaller,
    sha256_of,
    write_icon_file,
    write_version_file,
)

WORK = ROOT / "build_fast"
APP_DIR = DIST / APP_NAME
SHORTCUT_NAME = "Create_Desktop_Shortcut.cmd"
RELEASE_ZIP = DIST / f"{APP_NAME}_v{VERSION}_win64_onedir.zip"

SHORTCUT_SCRIPT = """@echo off
setlocal
set "NEKOSCOPE_DIR=%~dp0"
if not exist "%NEKOSCOPE_DIR%NekoScope.exe" (
    echo NekoScope.exe was not found beside this script.
    pause
    exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
 "$app = Join-Path $env:NEKOSCOPE_DIR 'NekoScope.exe';" ^
 "$desktop = [Environment]::GetFolderPath('Desktop');" ^
 "$link = Join-Path $desktop 'NekoScope.lnk';" ^
 "$shell = New-Object -ComObject WScript.Shell;" ^
 "$shortcut = $shell.CreateShortcut($link);" ^
 "$shortcut.TargetPath = $app;" ^
 "$shortcut.WorkingDirectory = $env:NEKOSCOPE_DIR.TrimEnd('\\');" ^
 "$shortcut.IconLocation = $app + ',0';" ^
 "$shortcut.Description = 'NekoScope serial / TCP frame monitor';" ^
 "$shortcut.Save()"
if errorlevel 1 (
    echo Failed to create the desktop shortcut.
    pause
    exit /b 1
)
echo Desktop shortcut created: NekoScope
pause
"""


def write_shortcut_script() -> object:
    path = APP_DIR / SHORTCUT_NAME
    path.write_text(SHORTCUT_SCRIPT, encoding="ascii")
    return path


def package_release() -> tuple[object, str]:
    RELEASE_ZIP.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(RELEASE_ZIP, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(APP_DIR.rglob("*")):
            if path.is_file():
                archive.write(path, arcname=f"{APP_NAME}/{path.relative_to(APP_DIR).as_posix()}")
        readme = ROOT / "README.md"
        if readme.exists():
            archive.write(readme, arcname="README.md")
    return RELEASE_ZIP, sha256_of(RELEASE_ZIP)


def main() -> None:
    if not ensure_pyinstaller():
        return
    if not ENTRY.exists():
        print(f"找不到入口文件: {ENTRY}")
        return

    write_version_file(WORK)
    write_icon_file(WORK)
    print(f"开始打包分开版 {APP_NAME}.exe（v{VERSION}，目录版）...")
    subprocess.run(base_build_command(WORK, "--onedir"), cwd=ROOT, check=True)

    exe = APP_DIR / f"{APP_NAME}.exe"
    if not exe.exists():
        print("打包结束但未找到产物，请检查 PyInstaller 输出。")
        return
    shortcut = write_shortcut_script()
    total_bytes = sum(path.stat().st_size for path in APP_DIR.rglob("*") if path.is_file())
    release_zip, digest = package_release()

    print(f"\n完成：{exe}（目录共 {total_bytes / (1024 * 1024):.1f} MB）")
    print(f"快捷方式脚本：{shortcut}")
    print(f"发布包：{release_zip}")
    print(f"SHA256：{digest}")
    print("把整个 NekoScope 文件夹拷到目标电脑；双击 cmd 脚本即可创建桌面快捷方式。")
    print("目录版启动快，适合日常使用；单文件分发用 build.py。")


if __name__ == "__main__":
    main()
