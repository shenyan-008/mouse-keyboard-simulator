"""通用配置事务专项；所有文件均在隔离工作树持久沙盒。"""

import json
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest

from core.config_manager import ConfigManager


@pytest.fixture
def config_root(tmp_path):
    root = tmp_path / f"config-transactions-{uuid4().hex}"
    root.mkdir(parents=True, exist_ok=False)
    return root


def manager(tmp_path):
    return ConfigManager(str(tmp_path / "config.json"), tmp_path / "lists")


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def test_save_config_creates_backup_and_explicit_restore(config_root):
    cm = manager(config_root)
    original = {"version": "old", "ui": {"theme": "default"}}
    write_json(Path(cm.config_file), original)

    assert cm.save_config({"version": "new", "ui": {"theme": "dark"}}) is True
    assert json.loads(Path(cm.config_file).read_text(encoding="utf-8"))["version"] == "new"
    backups = cm.list_config_backups()
    assert len(backups) == 1
    assert cm.restore_config_backup(backups[0]) is True
    assert json.loads(Path(cm.config_file).read_text(encoding="utf-8")) == original


def test_step_save_is_transactional_when_second_replace_fails(config_root):
    cm = manager(config_root)
    main = {"step_lists": {"测试": [{"type": "delay", "duration": 1}]}, "current_step_list": "测试"}
    write_json(Path(cm.config_file), main)
    old_steps = [{"type": "delay", "duration": 1}]
    step_path = Path(cm._get_step_list_config_path("测试"))
    write_json(step_path, {"list_name": "测试", "steps": old_steps})

    import core.config_transaction as tx

    real_replace = tx.os.replace
    calls = {"count": 0}

    def fail_second(source, target):
        calls["count"] += 1
        if calls["count"] == 2:
            raise OSError("模拟替换失败")
        return real_replace(source, target)

    with patch.object(tx.os, "replace", side_effect=fail_second):
        assert cm.save_step_list("测试", [{"type": "delay", "duration": 9}]) is False

    assert json.loads(Path(cm.config_file).read_text(encoding="utf-8")) == main
    assert json.loads(step_path.read_text(encoding="utf-8"))["steps"] == old_steps


def test_reading_step_lists_does_not_create_missing_files(config_root):
    cm = manager(config_root)
    write_json(Path(cm.config_file), {"step_lists": {"只读": []}, "current_step_list": "只读"})
    assert cm.get_step_lists() == {"只读": []}
    assert not Path(cm._get_step_list_config_path("只读")).exists()


def test_rename_writes_new_file_and_recycles_old_after_main_commit(config_root):
    cm = manager(config_root)
    main = {"step_lists": {"旧": [{"type": "delay"}]}, "current_step_list": "旧"}
    write_json(Path(cm.config_file), main)
    old_path = Path(cm._get_step_list_config_path("旧"))
    write_json(old_path, {"list_name": "旧", "steps": main["step_lists"]["旧"]})

    with patch.object(cm, "_move_to_recycle_bin", return_value=True) as recycle:
        assert cm.rename_step_list("旧", "新") is True

    assert recycle.call_count == 1
    assert Path(cm._get_step_list_config_path("新")).exists()
    saved = json.loads(Path(cm.config_file).read_text(encoding="utf-8"))
    assert saved["current_step_list"] == "新"
    assert "新" in saved["step_lists"] and "旧" not in saved["step_lists"]
