"""打包脚本的共享常量与工具，供 build.py / build_fast.py 复用。"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

from monitor import __version__ as VERSION

ROOT = Path(__file__).resolve().parent
APP_NAME = "NekoScope"
ENTRY = ROOT / "main.py"
ASSETS = ROOT / "monitor" / "assets"
DIST = ROOT / "dist"

# 运行期动态导入 / 按名称加载的模块，PyInstaller 静态分析看不到
HIDDEN_IMPORTS = [
    "PySide6.QtSvg",
    "serial.tools.list_ports",
    "serial.tools.list_ports_windows",
]

# 完全不用的重型依赖，排除后体积更小
EXCLUDES = [
    "tkinter",
    "PyQt5",
    "PyQt6",
    "matplotlib",
    "scipy",
    "IPython",
    "pytest",
    "OpenGL",
    "pyqtgraph",
    "pyqtgraph.opengl",
]


def sha256_of(path: Path) -> str:
    """分块计算哈希，避免把上百 MB 的 exe 一次性读进内存。"""

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def version_infoText(work: Path, company: str = APP_NAME) -> str:
    parts = [int(part) for part in VERSION.split(".") if part.isdigit()]
    version_tuple = tuple((parts + [0, 0, 0, 0])[:4])
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={version_tuple},
    prodvers={version_tuple},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', '{company}'),
        StringStruct('FileDescription', 'NekoScope serial / TCP frame monitor'),
        StringStruct('FileVersion', '{VERSION}'),
        StringStruct('InternalName', '{APP_NAME}'),
        StringStruct('OriginalFilename', '{APP_NAME}.exe'),
        StringStruct('ProductName', '{company}'),
        StringStruct('ProductVersion', '{VERSION}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def write_version_file(work: Path) -> Path:
    work.mkdir(parents=True, exist_ok=True)
    path = work / "version_info.txt"
    path.write_text(version_infoText(work), encoding="utf-8")
    return path


def write_icon_file(work: Path) -> Path:
    from monitor.icons import write_ico

    work.mkdir(parents=True, exist_ok=True)
    path = work / "NekoScope.ico"
    write_ico(path)
    return path


def base_build_command(work: Path, mode: str) -> list[str]:
    """mode 为 --onefile 或 --onedir。"""

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        mode,
        "--windowed",
        "--name",
        APP_NAME,
        "--distpath",
        str(DIST),
        "--workpath",
        str(work),
        "--specpath",
        str(work),
    ]
    for name in HIDDEN_IMPORTS:
        cmd += ["--hidden-import", name]
    for name in EXCLUDES:
        cmd += ["--exclude-module", name]
    if ASSETS.is_dir():
        cmd += ["--add-data", f"{ASSETS}{os.pathsep}monitor/assets"]
    version_file = work / "version_info.txt"
    icon_file = work / "NekoScope.ico"
    if version_file.exists():
        cmd += ["--version-file", str(version_file)]
    if icon_file.exists():
        cmd += ["--icon", str(icon_file)]
    cmd.append(str(ENTRY))
    return cmd


def ensure_pyinstaller() -> bool:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("缺少 PyInstaller，请先运行: pip install pyinstaller")
        return False
    if sys.platform != "win32":
        print("打包脚本目前只针对 Windows")
        return False
    return True
