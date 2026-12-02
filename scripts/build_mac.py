#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""macOS 原生打包脚本：构建 .app 应用包、特签 (codesign)、.dmg 磁盘镜像与 .zip 压缩包。

输出目录：dist/v<版本号>-macos-<架构>/
包含：
- 自动模拟鼠标键盘程序.app（含自动转换的 .icns 图标、Info.plist Retina/AppleEvents 声明、Ad-hoc 签名）
- 首次打开修复权限.command（一键移除 Gatekeeper 下载隔离标记并打开辅助功能设置）
- 自动模拟鼠标键盘程序_v<版本号>_macOS_<架构>.dmg
- 自动模拟鼠标键盘程序_v<版本号>_macOS_<架构>.zip
- 版本信息.txt（含 SHA-256）
"""

import argparse
from datetime import datetime
import hashlib
import os
from pathlib import Path
import platform
import plistlib
import shutil
import stat
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.version import APP_TITLE, APP_VERSION

BUNDLE_ID = "com.autosimulator.mousekeyboardsimulator"
ICONSET_SIZES = (16, 32, 64, 128, 256, 512)


def generate_icns_from_ico(ico_path: Path, work_dir: Path, run_cmd=subprocess.run) -> Path:
    """用 Pillow 将 app_icon.ico 拆成标准 .iconset，再调用 macOS iconutil 合成 .icns。"""
    from PIL import Image

    iconset_dir = work_dir / "app_icon.iconset"
    iconset_dir.mkdir(parents=True, exist_ok=True)
    img = Image.open(ico_path).convert("RGBA")
    for size in ICONSET_SIZES:
        resized_1x = img.resize((size, size), Image.LANCZOS)
        resized_1x.save(iconset_dir / f"icon_{size}x{size}.png", format="PNG")
        resized_2x = img.resize((size * 2, size * 2), Image.LANCZOS)
        resized_2x.save(iconset_dir / f"icon_{size}x{size}@2x.png", format="PNG")

    icns_path = work_dir / "app_icon.icns"
    proc = run_cmd(
        ["iconutil", "-c", "icns", str(iconset_dir), "-o", str(icns_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0 and icns_path.is_file():
        return icns_path
    return ico_path


def patch_app_info_plist(plist_path: Path, version: str = APP_VERSION) -> None:
    """补充 macOS Retina 高清渲染与辅助功能/窗口查询用途说明。"""
    if not plist_path.is_file():
        return
    with plist_path.open("rb") as fp:
        data = plistlib.load(fp)
    data["CFBundleDisplayName"] = APP_TITLE
    data["CFBundleName"] = APP_TITLE
    data["CFBundleIdentifier"] = BUNDLE_ID
    data["CFBundleShortVersionString"] = version
    data["CFBundleVersion"] = version
    data["NSHighResolutionCapable"] = True
    data["LSMinimumSystemVersion"] = "11.0"
    data["NSAppleEventsUsageDescription"] = "用于获取当前活动窗口坐标以执行相对窗口鼠标定位。"
    with plist_path.open("wb") as fp:
        plistlib.dump(data, fp)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="构建 macOS .app / .dmg / .zip 发布成品")
    parser.add_argument(
        "--arch-label",
        default=None,
        help="覆盖产物架构后缀（默认自动读取 platform.machine()，如 arm64 或 x86_64）",
    )
    parser.add_argument(
        "--skip-dmg",
        action="store_true",
        help="仅生成 .app 与 .zip，跳过 hdiutil .dmg 生成",
    )
    return parser.parse_args(argv)


def main(argv=None):
    if sys.platform != "darwin":
        print("错误：scripts/build_mac.py 必须在 macOS 系统（本机 MacBook 或 GitHub Actions macOS Runner）上运行。")
        return 2

    args = parse_args(argv)
    arch = args.arch_label or platform.machine().lower() or "macos"
    tag = f"v{APP_VERSION}-macos-{arch}"
    outdir = PROJECT / "dist" / tag
    work = PROJECT / "build" / tag
    app_bundle = outdir / f"{APP_TITLE}.app"

    if app_bundle.exists() or work.exists():
        print("已存在同版本构建目录，拒绝覆盖（遵循零覆盖原则）：")
        print("APP", app_bundle)
        print("BUILD", work)
        return 2

    work.mkdir(parents=True, exist_ok=True)
    outdir.mkdir(parents=True, exist_ok=True)

    ico_path = PROJECT / "app_icon.ico"
    icon_arg = generate_icns_from_ico(ico_path, work) if ico_path.is_file() else None

    rthook_path = work / "pyi_rth_macos_env.py"
    rthook_path.write_text(
        "import os\n"
        "os.environ.setdefault('OPENSSL_CONF', '/dev/null')\n"
        "os.environ.setdefault('OPENSSL_MODULES', '/dev/null')\n"
        "os.environ.setdefault('TERMINFO', '/usr/share/terminfo')\n",
        encoding="utf-8",
    )

    pyi_dist = work / "pyinstaller_dist"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--name",
        APP_TITLE,
        "--osx-bundle-identifier",
        BUNDLE_ID,
        "--runtime-hook",
        str(rthook_path),
        "--exclude-module",
        "tkinter",
        "--exclude-module",
        "_tkinter",
        "--exclude-module",
        "mouseinfo",
        "--add-data",
        f"{ico_path}{os.pathsep}.",
        "--hidden-import",
        "pynput.keyboard._darwin",
        "--hidden-import",
        "pynput.mouse._darwin",
        "--hidden-import",
        "pynput._util.darwin",
        "--hidden-import",
        "pynput._util.darwin_vks",
        "--hidden-import",
        "pyautogui._pyautogui_osx",
        "--hidden-import",
        "Quartz",
        "--distpath",
        str(pyi_dist),
        "--workpath",
        str(work),
        "--specpath",
        str(work),
    ]
    if icon_arg is not None:
        cmd.extend(["--icon", str(icon_arg)])
    cmd.append(str(PROJECT / "main.py"))

    print("BUILD_MAC_VERSION", APP_VERSION, "ARCH", arch)
    subprocess.run(cmd, cwd=str(PROJECT), check=True)
    built_app = pyi_dist / f"{APP_TITLE}.app"
    if not built_app.is_dir():
        print("APP BUNDLE MISSING:", built_app)
        return 1
    subprocess.run(["ditto", str(built_app), str(app_bundle)], check=True)

    patch_app_info_plist(app_bundle / "Contents" / "Info.plist", APP_VERSION)

    # Apple Silicon (arm64) 强制要求至少具备 Ad-hoc 签名，否则内核直接拒绝运行并提示“已损坏”
    subprocess.run(
        ["codesign", "--force", "--deep", "--sign", "-", str(app_bundle)],
        check=True,
    )

    # 准备同级便携文件与辅助脚本（绝不包含任何个人配置）
    (outdir / "data" / "configs").mkdir(parents=True, exist_ok=True)
    for doc_name in ("LICENSE", "README.md"):
        src = PROJECT / doc_name
        if src.is_file():
            shutil.copy2(src, outdir / doc_name)

    helper_src = PROJECT / "scripts" / "首次打开修复权限.command"
    if helper_src.is_file():
        helper_dst = outdir / "首次打开修复权限.command"
        helper_dst.write_bytes(helper_src.read_bytes().replace(b"\r\n", b"\n"))
        helper_dst.chmod(helper_dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    # 使用 ditto 打包 .zip（完整保留 macOS .app 内部符号链接与可执行权限）
    zip_name = f"{APP_TITLE}_v{APP_VERSION}_macOS_{arch}.zip"
    zip_path = outdir / zip_name
    stage_dir = work / "release_stage"
    stage_root = stage_dir / f"{APP_TITLE}_v{APP_VERSION}_macOS_{arch}"
    stage_root.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ditto", str(app_bundle), str(stage_root / app_bundle.name)], check=True)
    for extra in ("首次打开修复权限.command", "LICENSE", "README.md"):
        if (outdir / extra).exists():
            shutil.copy2(outdir / extra, stage_root / extra)
    (stage_root / "data" / "configs").mkdir(parents=True, exist_ok=True)
    demo_src = PROJECT / "examples" / "demo_steps.json"
    if demo_src.is_file():
        (stage_root / "examples").mkdir(parents=True, exist_ok=True)
        shutil.copy2(demo_src, stage_root / "examples" / "demo_steps.json")

    subprocess.run(
        ["ditto", "-c", "-k", "--keepParent", str(stage_root), str(zip_path)],
        check=True,
    )
    zip_sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()

    dmg_sha = None
    dmg_path = outdir / f"{APP_TITLE}_v{APP_VERSION}_macOS_{arch}.dmg"
    if not args.skip_dmg and shutil.which("hdiutil"):
        dmg_proc = subprocess.run(
            [
                "hdiutil",
                "create",
                "-volname",
                f"{APP_TITLE} v{APP_VERSION}",
                "-srcfolder",
                str(stage_root),
                "-ov",
                "-format",
                "UDZO",
                str(dmg_path),
            ],
            check=False,
        )
        if dmg_proc.returncode == 0 and dmg_path.is_file():
            dmg_sha = hashlib.sha256(dmg_path.read_bytes()).hexdigest()

    lines = [
        f"程序: {APP_TITLE} (macOS)",
        f"版本: v{APP_VERSION}",
        f"架构: {arch}",
        f"构建时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"应用包: {app_bundle.name}",
        f"ZIP 文件: {zip_path.name} ({zip_path.stat().st_size} 字节)",
        f"ZIP SHA256: {zip_sha}",
    ]
    if dmg_sha:
        lines.append(f"DMG 文件: {dmg_path.name} ({dmg_path.stat().st_size} 字节)")
        lines.append(f"DMG SHA256: {dmg_sha}")
    (outdir / "版本信息.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
