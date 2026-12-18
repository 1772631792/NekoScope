"""打包为单文件 Windows 程序：python build.py

产物：dist/NekoScope.exe（双击即用，目标机器不需要 Python 环境）
依赖：pip install pyinstaller
"""

from __future__ import annotations

import subprocess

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

WORK = ROOT / "build"


def main() -> None:
    if not ensure_pyinstaller():
        return
    if not ENTRY.exists():
        print(f"找不到入口文件: {ENTRY}")
        return

    write_version_file(WORK)
    write_icon_file(WORK)
    print(f"开始打包 {APP_NAME}.exe（v{VERSION}，单文件）...")
    subprocess.run(base_build_command(WORK, "--onefile"), cwd=ROOT, check=True)

    exe = DIST / f"{APP_NAME}.exe"
    if not exe.exists():
        print("打包结束但未找到产物，请检查 PyInstaller 输出。")
        return
    size_mb = exe.stat().st_size / (1024 * 1024)
    print(f"\n完成：{exe}（{size_mb:.1f} MB）")
    print(f"SHA256：{sha256_of(exe)}")
    print("单文件版启动时需解压到临时目录，启动会稍慢；追求启动速度请用 build_fast.py。")


if __name__ == "__main__":
    main()
