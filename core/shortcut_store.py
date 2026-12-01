"""只更新快捷键设置，保留原文件字节备份；不会写任何步骤文件。"""
import json
import os
from pathlib import Path
from uuid import uuid4
from core.shortcut_manager import validate_shortcuts


def save_shortcuts(config_file, mapping):
    normalized, conflicts = validate_shortcuts(mapping)
    if conflicts:
        raise ValueError("快捷键重复或已被程序占用")
    path = Path(config_file).absolute()
    original = path.read_bytes() if path.exists() else None
    config = json.loads(original.decode("utf-8-sig")) if original is not None else {}
    if not isinstance(config, dict) or not isinstance(config.get("ui", {}), dict):
        raise ValueError("配置结构损坏，未覆盖原文件")
    config.setdefault("ui", {})["shortcuts"] = normalized
    payload = json.dumps(config, ensure_ascii=False, indent=2).encode("utf-8")
    if original is not None and original == payload:
        return True
    path.parent.mkdir(parents=True, exist_ok=True)
    identifier = uuid4().hex
    staged = path.with_name(path.name + ".shortcuts-pending-" + identifier)
    with staged.open("xb") as output:
        output.write(payload)
        output.flush()
        os.fsync(output.fileno())
    if original is not None:
        # 单文件滚动备份：既保留最近一版原始字节且兼容 .shortcuts-backup-* 检索，又避免无限堆积
        backup_path = path.with_name(path.name + ".shortcuts-backup-latest")
        with backup_path.open("wb") as backup:
            backup.write(original)
            backup.flush()
            os.fsync(backup.fileno())
    os.replace(staged, path)
    # 失败时旧配置与未完成写入均保留，不自动清理。
    return True
