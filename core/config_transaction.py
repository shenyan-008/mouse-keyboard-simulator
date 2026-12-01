"""配置文件的候选写入、单文件滚动备份和可回退事务。"""

import json
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4


ROLLING_BACKUP_SUFFIX = ".bak"


class ConfigTransactionError(RuntimeError):
    """配置候选文件无法安全提交。"""


def _token():
    return f"{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}-{uuid4().hex}"


def _payload(data):
    return json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")


def _write_bytes(path, content, exclusive=False):
    mode = "xb" if exclusive else "wb"
    with path.open(mode) as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())


def rolling_backup_path(path):
    """配置文件对应的单文件滚动备份路径（例如 config.json.bak）。"""
    path = Path(path).absolute()
    return path.with_name(path.name + ROLLING_BACKUP_SUFFIX)


def _prepare(path, data, identifier):
    path = Path(path).absolute()
    path.parent.mkdir(parents=True, exist_ok=True)
    content = _payload(data)
    json.loads(content.decode("utf-8"))
    original = path.read_bytes() if path.exists() else None
    if original is not None and original == content:
        # 内容完全一致：不写入、不生成备份，避免无意义的备份堆积
        return path, original, None, None
    pending = path.with_name(f"{path.name}.pending-{identifier}")
    _write_bytes(pending, content, exclusive=True)
    backup = None
    if original is not None:
        try:
            loaded_original = json.loads(original.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            # 原文件已损坏：不把它写入 .bak，避免覆盖仍然可用的上一版备份
            backup = None
        else:
            if isinstance(loaded_original, dict):
                # 仅在候选文件已安全落盘后，再刷新单文件滚动备份，避免候选写入失败提前污染 .bak
                backup = rolling_backup_path(path)
                _write_bytes(backup, original, exclusive=False)
    return path, original, pending, backup


def save_json(path, data):
    """安全保存单个 JSON；内容未变化时不写入，也不产生新文件。"""
    prepared = _prepare(path, data, _token())
    target, _original, pending, _backup = prepared
    if pending is None:
        return True
    os.replace(pending, target)
    return True


def save_json_transaction(entries):
    """按顺序原子替换多个 JSON，失败时恢复已存在的原文件。"""
    identifier = _token()
    prepared = [_prepare(path, data, identifier) for path, data in entries]
    changed = [item for item in prepared if item[2] is not None]
    replaced = []
    try:
        for target, original, pending, _backup in changed:
            os.replace(pending, target)
            replaced.append((target, original))
    except Exception as exc:
        restore_errors = []
        for target, original in reversed(replaced):
            if original is not None:
                restore = target.with_name(f"{target.name}.restore-{identifier}")
                try:
                    _write_bytes(restore, original, exclusive=True)
                    os.replace(restore, target)
                except Exception as restore_exc:
                    restore_errors.append(f"{target}: {restore_exc}")
            else:
                restore_errors.append(f"{target}: 新建文件已提交，无法无删除回滚")
        if restore_errors:
            raise ConfigTransactionError(
                f"配置事务提交失败: {exc}; 回滚未完成: {'; '.join(restore_errors)}"
            ) from exc
        raise ConfigTransactionError(f"配置事务提交失败，原文件已恢复: {exc}") from exc
    return True


def list_backups(path):
    """列出备份：单文件滚动备份优先，兼容历史遗留的 .backup-* 文件。"""
    path = Path(path).absolute()
    backups = []
    rolling = path.with_name(path.name + ROLLING_BACKUP_SUFFIX)
    if rolling.exists():
        backups.append(rolling)
    backups.extend(path.parent.glob(f"{path.name}.backup-*"))
    return sorted(backups, key=lambda item: item.stat().st_mtime, reverse=True)


def restore_backup(path, backup_path):
    """显式恢复指定备份；恢复前当前内容会写入滚动备份。"""
    target = Path(path).absolute()
    backup = Path(backup_path).absolute()
    if backup not in list_backups(target):
        raise ValueError("备份路径不属于当前配置文件")
    data = json.loads(backup.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("备份不是配置对象")
    return save_json(target, data)
