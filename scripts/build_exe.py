#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按版本号构建便携 exe：dist\\v<版本号>\\ 一个版本一个文件夹。

每个版本文件夹包含：exe + data\\ + 版本信息.txt。
不删除、不覆盖任何已有版本产物。
"""

import argparse
import hashlib
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from core.version import APP_TITLE, APP_VERSION

EXE_NAME = f"{APP_TITLE}.exe"


def version_info_text(version):
    numbers = [int(part) for part in version.split(".")]
    numbers += [0] * (4 - len(numbers))
    fixed = tuple(numbers[:4])
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={fixed}, prodvers={fixed},
    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0,0)
  ),
  kids=[
    StringFileInfo([
      StringTable('080404b0', [
        StringStruct('CompanyName', '{APP_TITLE}'),
        StringStruct('FileDescription', '{APP_TITLE}'),
        StringStruct('FileVersion', '{version}'),
        StringStruct('InternalName', '{APP_TITLE}'),
        StringStruct('OriginalFilename', '{EXE_NAME}'),
        StringStruct('ProductName', '{APP_TITLE}'),
        StringStruct('ProductVersion', '{version}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"""


def latest_previous_data():
    """升级时优先沿用最近一个版本的 data，避免配置倒退；否则用项目 data。"""
    candidates = [path for path in (PROJECT / "dist").glob("v*/data")
                  if (path / "config.json").exists()]
    if candidates:
        return max(candidates, key=lambda path: path.stat().st_mtime)
    project_data = PROJECT / "data"
    if (project_data / "config.json").exists():
        return project_data
    return None


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="构建版本化便携 exe（dist/v<版本号>/）")
    parser.add_argument(
        "--include-local-data",
        action="store_true",
        help="将本机已有 data/ 配置一并复制到打包目录（仅限个人便携使用，公开发布请勿开启）",
    )
    parser.add_argument(
        "--windowed",
        action="store_true",
        help="使用 --windowed 无控制台窗口模式打包（默认带控制台以便查看日志）",
    )
    parser.add_argument(
        "--outdir-tag",
        default="",
        help="可选自定义输出子目录名（如 v1.0.9-windows-x64，避免覆盖已存在的同版本目录；默认使用 v<APP_VERSION>）",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    folder_tag = args.outdir_tag.strip() if getattr(args, "outdir_tag", "") else f"v{APP_VERSION}"
    outdir = PROJECT / "dist" / folder_tag
    work = PROJECT / "build" / folder_tag
    exe = outdir / EXE_NAME
    if exe.exists() or work.exists():
        print("已存在同版本构建产物，拒绝覆盖（按非必要不删除原则）：")
        print("EXE", exe)
        print("BUILD", work)
        return 2

    work.mkdir(parents=True, exist_ok=True)
    version_file = work / "version_info.txt"
    version_file.write_text(version_info_text(APP_VERSION), encoding="utf-8")

    console_flag = "--windowed" if args.windowed else "--console"
    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--onefile", console_flag,
        "--name", APP_TITLE,
        "--icon", str(PROJECT / "app_icon.ico"),
        "--add-data", f"{PROJECT / 'app_icon.ico'};.",
        "--version-file", str(version_file),
        "--distpath", str(outdir),
        "--workpath", str(work),
        "--specpath", str(work),
        str(PROJECT / "main.py"),
    ]
    print("BUILD_VERSION", APP_VERSION)
    print("RUN", subprocess.list2cmdline(command))
    subprocess.run(command, cwd=str(PROJECT), check=True)
    if not exe.exists():
        print("EXE MISSING")
        return 1

    data_source = None
    if args.include_local_data:
        data_source = latest_previous_data()
        if data_source is not None:
            shutil.copytree(data_source, outdir / "data")
    else:
        # 开源安全默认：只建干净空 data/configs 目录，绝不泄露开发者本机个人配置
        (outdir / "data" / "configs").mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    meta = outdir / "版本信息.txt"
    meta.write_text(
        f"程序: {APP_TITLE}\n版本: v{APP_VERSION}\n"
        f"构建时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"文件: {EXE_NAME}\n大小: {exe.stat().st_size} 字节\n"
        f"SHA256: {digest}\n数据目录: data\\（配置、步骤列表、滚动备份）\n",
        encoding="utf-8",
    )
    print("VERSION", APP_VERSION)
    print("EXE", exe, exe.stat().st_size)
    print("SHA256", digest)
    print("DATA_SOURCE", data_source or "CLEAN_EMPTY_DATA")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
