"""配置持久化安全、重命名防碰撞、JSON结构校验与滚动备份专项测试（完全隔离于 tmp_path）。"""

import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from core.config_manager import ConfigManager
from core.config_paths import migrate_into_program_data
from core.config_transaction import save_json
from core.shortcut_store import save_shortcuts


def _cm(tmp_path):
    return ConfigManager(str(tmp_path / "config.json"), str(tmp_path / "configs"))


def test_windows_reserved_names_are_prefixed(tmp_path):
    cm = _cm(tmp_path)
    for reserved in ("CON", "con", "NUL", "PRN", "AUX", "COM1", "LPT9"):
        sanitized = cm._sanitize_filename(reserved)
        assert sanitized.upper() != reserved.upper()
        assert sanitized.startswith("list_")
    # 常见合法名称保持原有映射不变
    assert cm._sanitize_filename("我的步骤1") == "我的步骤1"
    assert cm._sanitize_filename("Zoom") == "Zoom"


def test_case_only_rename_does_not_recycle_newly_written_file(tmp_path):
    cm = _cm(tmp_path)
    assert cm.create_new_step_list("Test") == "Test"
    steps = [{"type": "delay", "duration": 2.0, "description": "保留步骤"}]
    assert cm.save_step_list("Test", steps) is True

    with patch.object(cm, "_move_to_recycle_bin", return_value=True) as recycle:
        assert cm.rename_step_list("Test", "test") is True

    # Windows 上 Test.json 与 test.json 指向同一物理文件，绝不能被送进回收站
    if os.name == "nt":
        recycle.assert_not_called()
    assert Path(cm._get_step_list_config_path("test")).exists()
    assert cm.get_step_list("test") == steps
    assert cm.get_current_step_list_name() == "test"


def test_filename_collision_rejected_on_create_and_rename(tmp_path):
    cm = _cm(tmp_path)
    errors = []
    cm.config_error.connect(errors.append)
    assert cm.create_new_step_list("a/b") == "a/b"
    assert cm.create_new_step_list("a:b") is None
    assert any("相同文件名" in msg for msg in errors)

    assert cm.create_new_step_list("other") == "other"
    assert cm.rename_step_list("other", "a:b") is False


def test_non_dict_json_falls_back_to_backup(tmp_path):
    cm = _cm(tmp_path)
    good = {"version": "1.0", "ui": {"theme": "dark"}, "current_step_list": "我的步骤1", "step_lists": {"我的步骤1": []}}
    assert cm.save_config(good) is True
    # 写入第二版以产生 .bak，再将主文件破坏为合法 JSON 数组 []
    assert cm.save_config({**good, "version": "2.0"}) is True
    Path(cm.config_file).write_text("[]", encoding="utf-8")

    loaded = cm.load_config()
    assert cm.last_load_used_backup is True
    assert loaded["ui"]["theme"] == "dark"

    # 步骤列表主文件被破坏为数组时回退到 .bak
    assert cm.save_step_list("我的步骤1", [{"type": "delay", "duration": 1}]) is True
    assert cm.save_step_list("我的步骤1", [{"type": "delay", "duration": 2}]) is True
    step_path = Path(cm._get_step_list_config_path("我的步骤1"))
    step_path.write_text('["not-a-dict"]', encoding="utf-8")
    assert cm.get_step_list("我的步骤1") == [{"type": "delay", "duration": 1}]


def test_get_recent_projects_is_read_only(tmp_path):
    cm = _cm(tmp_path)
    existing = tmp_path / "exists.json"
    existing.write_text("{}", encoding="utf-8")
    cfg = cm._get_default_config()
    cfg["recent_projects"] = [str(existing), str(tmp_path / "missing.json")]
    assert cm.save_config(cfg) is True

    with patch.object(cm, "save_config") as save_mock:
        valid = cm.get_recent_projects()
    assert valid == [str(existing)]
    save_mock.assert_not_called()


def test_shortcut_store_uses_single_rolling_backup_and_skips_unchanged(tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"ui": {"theme": "light"}}), encoding="utf-8")
    m1 = {"start": "F8", "stop": "F6", "pause": "F7", "emergency_stop": "ESC"}
    m2 = {"start": "F9", "stop": "F6", "pause": "F7", "emergency_stop": "ESC"}
    assert save_shortcuts(cfg, m1) is True
    assert save_shortcuts(cfg, m2) is True
    assert save_shortcuts(cfg, m2) is True  # 无变化不重写

    backups = list(tmp_path.glob("config.json.shortcuts-backup-*"))
    assert len(backups) == 1
    assert json.loads(backups[0].read_text(encoding="utf-8"))["ui"]["shortcuts"]["start"] == "F8"


def test_pending_write_failure_does_not_overwrite_existing_backup(tmp_path):
    target = tmp_path / "config.json"
    save_json(target, {"v": 1})
    save_json(target, {"v": 2})
    bak = tmp_path / "config.json.bak"
    assert json.loads(bak.read_text(encoding="utf-8")) == {"v": 1}

    with patch("core.config_transaction._write_bytes", side_effect=OSError("disk full")):
        with pytest.raises(OSError):
            save_json(target, {"v": 3})
    assert json.loads(bak.read_text(encoding="utf-8")) == {"v": 1}


def test_migrate_into_program_data_stops_after_first_valid_source(tmp_path):
    src1 = tmp_path / "src1"
    src2 = tmp_path / "src2"
    target = tmp_path / "data"
    (src1 / "configs").mkdir(parents=True)
    (src2 / "configs").mkdir(parents=True)
    (src1 / "config.json").write_text('{"from": 1}', encoding="utf-8")
    (src1 / "configs" / "a.json").write_text('{"steps": []}', encoding="utf-8")
    (src2 / "config.json").write_text('{"from": 2}', encoding="utf-8")
    (src2 / "configs" / "b.json").write_text('{"steps": []}', encoding="utf-8")

    with patch("core.config_paths.legacy_config_sources", return_value=[src1, src2]):
        report = migrate_into_program_data(target_root=target)

    assert not report["errors"]
    assert json.loads((target / "config.json").read_text(encoding="utf-8")) == {"from": 1}
    assert (target / "configs" / "a.json").exists()
    assert not (target / "configs" / "b.json").exists()
