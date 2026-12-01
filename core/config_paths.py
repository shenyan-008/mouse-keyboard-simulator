#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""配置目录解析与旧配置迁移（便携模式）。

所有运行数据统一放在程序目录下的 ``data\\`` 文件夹：
  <程序目录>/data/config.json
  <程序目录>/data/config.json.bak
  <程序目录>/data/configs/*.json
打包为 exe 后“程序目录”就是 exe 所在目录；整个文件夹可整体拷走。
本模块不向 %LOCALAPPDATA%、%APPDATA% 或注册表写入任何内容；
旧位置仅作为一次性迁移来源读取，复制后原文件保留。
"""

import hashlib
import os
import sys
from pathlib import Path

APP_NAME = "自动模拟鼠标键盘程序"
DATA_DIR_NAME = "data"
CONFIG_DIR_ENV = "MKS_CONFIG_DIR"
# 旧式按保存次数生成的备份标记：不迁移、不回收
LEGACY_BACKUP_MARKERS = (".backup-", ".pending-", ".restore-", ".corrupt-", ".migrate-tmp")


def _macos_bundle_parent(exe_path=None):
    """若处于 macOS .app 包内部 (MyApp.app/Contents/MacOS/MyApp)，返回 .app 所在的父目录。"""
    target = Path(exe_path or sys.executable).resolve()
    parts = target.parents
    if (
        len(parts) >= 3
        and parts[0].name == "MacOS"
        and parts[1].name == "Contents"
        and parts[2].name.endswith(".app")
    ):
        return parts[3] if len(parts) >= 4 else parts[2].parent
    return None


def project_root():
    """程序目录：源码运行时为项目根，Windows 打包后为 exe 目录，macOS .app 打包后为 .app 所在目录。"""
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin":
            bundle_dir = _macos_bundle_parent()
            if bundle_dir is not None:
                return bundle_dir
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def config_root():
    """程序目录下的 data 文件夹；macOS .app 若位于只读系统目录则自动回退到 Application Support。"""
    override = os.environ.get(CONFIG_DIR_ENV)
    if override:
        return Path(override).expanduser().absolute()
    root = project_root()
    if getattr(sys, "frozen", False) and sys.platform == "darwin":
        root_str = root.as_posix()
        readonly_prefixes = ("/Applications", "/System", "/Volumes/")
        if (
            root_str.startswith(readonly_prefixes)
            or "/AppTranslocation/" in root_str
            or not os.access(str(root), os.W_OK)
        ):
            return Path.home() / "Library" / "Application Support" / "AutoSimulator" / APP_NAME / DATA_DIR_NAME
    return root / DATA_DIR_NAME


def default_config_file():
    return config_root() / "config.json"


def default_config_dir():
    return config_root() / "configs"


def legacy_config_sources():
    """旧配置来源：程序目录（旧版本写在根目录）与旧版用户目录（仅读取迁移）。"""
    sources = [project_root()]
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        old_user_dir = Path(local_appdata) / "AutoSimulator" / APP_NAME
        if old_user_dir not in sources:
            sources.append(old_user_dir)
    return sources


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _read_bytes(path):
    with path.open("rb") as stream:
        return stream.read()


def _legacy_pairs(legacy_root, target_root):
    """列出需要迁移的旧配置：主配置、滚动备份、步骤列表及其滚动备份。"""
    pairs = []
    for name in ("config.json", "config.json.bak"):
        source = legacy_root / name
        if source.is_file():
            pairs.append((source, target_root / name))
    legacy_lists = legacy_root / "configs"
    if legacy_lists.is_dir():
        target_lists = target_root / "configs"
        for entry in sorted(legacy_lists.iterdir()):
            if not entry.is_file():
                continue
            if any(marker in entry.name for marker in LEGACY_BACKUP_MARKERS):
                continue
            if entry.name.endswith(".json") or entry.name.endswith(".json.bak"):
                pairs.append((entry, target_lists / entry.name))
    return pairs


def _copy_verified(source, destination):
    """复制并校验；返回 copied / identical / different。目标已存在时以目标为准。"""
    original = _read_bytes(source)
    if destination.exists():
        if _read_bytes(destination) == original:
            return "identical"
        return "different"
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".migrate-tmp")
    with temporary.open("wb") as stream:
        stream.write(original)
        stream.flush()
        os.fsync(stream.fileno())
    if _sha256(_read_bytes(temporary)) != _sha256(original):
        raise IOError("临时文件校验失败")
    os.replace(temporary, destination)
    if _sha256(_read_bytes(destination)) != _sha256(original):
        raise IOError("目标文件校验失败")
    return "copied"


def migrate_legacy_config(legacy_root=None, target_root=None, recycle_func=None):
    """把旧位置配置复制到目标目录，校验通过后可选回收源文件。

    默认只复制、不移动、不回收；``recycle_func`` 仅供显式调用时传入。
    只迁移主配置、滚动备份、步骤列表及其滚动备份；旧式
    ``*.backup-*`` 等按保存次数生成的备份不在迁移范围内。
    """
    legacy = Path(legacy_root or project_root()).absolute()
    target = Path(target_root or config_root()).absolute()
    result = {"target": str(target), "copied": [], "recycled": [], "kept": [], "errors": []}
    if legacy == target:
        return result
    target.mkdir(parents=True, exist_ok=True)
    sources_to_recycle = []
    for source, destination in _legacy_pairs(legacy, target):
        try:
            status = _copy_verified(source, destination)
            if status == "different":
                result["errors"].append(
                    f"{source}: 目标已存在且内容不同，未覆盖、未回收，源文件保留")
                continue
            if status == "identical":
                result["kept"].append(str(destination))
            else:
                result["copied"].append(str(destination))
            sources_to_recycle.append(source)
        except Exception as exc:
            result["errors"].append(f"{source}: 迁移失败 {exc}，源文件保留")
    if recycle_func is not None:
        for source in sources_to_recycle:
            try:
                if recycle_func(str(source)):
                    result["recycled"].append(str(source))
                else:
                    result["errors"].append(f"{source}: 移入回收站失败，源文件保留")
            except Exception as exc:
                result["errors"].append(f"{source}: 移入回收站异常 {exc}，源文件保留")
    else:
        result["kept"].extend(str(source) for source in sources_to_recycle)
    return result


def migrate_into_program_data(target_root=None):
    """首次运行时把旧位置配置复制进程序目录的 data 文件夹。

    目标已有 config.json 时不做任何迁移；只复制、不删除任何源文件。
    """
    target = Path(target_root or config_root()).absolute()
    report = {"target": str(target), "copied": [], "recycled": [], "kept": [], "errors": []}
    if (target / "config.json").exists():
        return report
    for source in legacy_config_sources():
        if source == target or not source.exists():
            continue
        if not (source / "config.json").exists() and not (source / "configs").is_dir():
            continue
        partial = migrate_legacy_config(source, target, recycle_func=None)
        for key in ("copied", "recycled", "kept", "errors"):
            report[key].extend(partial[key])
        # 命中首个含旧配置的权威来源后停止，避免混合多个历史目录造成配置冲突
        if partial["copied"] or partial["kept"]:
            break
    return report
