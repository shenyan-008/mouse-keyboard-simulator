#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""开源发布文件清单审计工具（只读清点，不修改或删除任何本地文件）。

用于核查当前仓库中哪些文件属于应公开发布到 GitHub 的源码/测试/文档，
哪些属于应隔离在本地的个人配置、开发过程日志或第三方辅助目录。
"""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

# 必须隔离在本地、绝不进入公开 GitHub 仓库的前缀或文件名
PRIVATE_PREFIXES = (
    ".claude/",
    "configs/",
    "data/",
    "dist/",
    "build/",
    "docs/",
    "issues/",
    "skills/",
    "%SystemDrive%/",
    "scripts/validation/",
)
PRIVATE_EXACT = {
    "AGENTS.md",
    "bug汇总.txt",
    "config.json",
    "config_countdown_test.json",
    "scripts/audit_inventory_20260922.py",
    "scripts/record_shortcuts_delivery_20260923.py",
    "scripts/research_repro_20260922.py",
    "scripts/write_handoff_20260923.py",
    "scripts/创建管理员版本.py",
    "scripts/修复打包问题.py",
    "scripts/check_shortcuts.py",
    "scripts/real_shortcut_acceptance.py",
    "scripts/real_shortcut_target.py",
    "scripts/real_input_acceptance.py",
    "scripts/real_input_target.py",
    "scripts/real_step_save_acceptance.py",
    "scripts/real_step_save_target.py",
    "scripts/debug_keyboard_config.py",
    "scripts/debug_sequence_list.py",
    "scripts/demo_random_text.py",
    "scripts/diagnose.py",
    "scripts/menu_key_solution.py",
    "scripts/quick_menu_test.py",
    "scripts/simple_keyboard_test.py",
    "tools/snapshot_after_split.txt",
    "tools/snapshot_api.py",
    "tools/snapshot_before_split.txt",
}

LEGACY_NON_PYTEST_TESTS = {
    "tests/test_engine_contracts.py",
    "tests/test_execution_safety.py",
    "tests/test_config_safety.py",
    "tests/test_config_transactions.py",
    "tests/test_custom_shortcuts.py",
    "tests/test_input_intervals.py",
    "tests/test_interval_controls.py",
    "tests/test_mouse_long_press.py",
    "tests/test_mouse_long_press_integration.py",
    "tests/test_step_undo.py",
    "tests/test_step_selection_save.py",
    "tests/test_step_save_shortcut.py",
    "tests/test_gui_reliability.py",
    "tests/test_startup_and_packaging.py",
    "tests/test_macos_compat.py",
    "tests/conftest.py",
}


def classify_tracked_files():
    safe_dir = str(ROOT).replace("\\", "/")
    raw = subprocess.check_output(
        ["git", "-c", f"safe.directory={safe_dir}", "-c", "core.quotePath=false", "ls-files"],
        cwd=ROOT,
    ).decode("utf-8")
    tracked = [line.strip() for line in raw.splitlines() if line.strip()]

    public_files = []
    excluded_private = []
    excluded_legacy_tests = []

    for rel in tracked:
        if rel in PRIVATE_EXACT or any(rel.startswith(prefix) for prefix in PRIVATE_PREFIXES):
            excluded_private.append(rel)
        elif rel.startswith("tests/") and rel not in LEGACY_NON_PYTEST_TESTS:
            excluded_legacy_tests.append(rel)
        else:
            public_files.append(rel)
    return public_files, excluded_private, excluded_legacy_tests


def main():
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    public_files, excluded_private, excluded_legacy_tests = classify_tracked_files()
    print(f"公开候选文件数: {len(public_files)}")
    print(f"已隔离私有/内部过程文件数: {len(excluded_private)}")
    print(f"已隔离历史一次性测试脚本数: {len(excluded_legacy_tests)}")
    print("--- PUBLIC CANDIDATES ---")
    for rel in public_files:
        print(f"  {rel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
