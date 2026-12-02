"""主程序启动、提权命令构造、GBK 输出防护与构建脚本参数验证（无真实 UAC、无真实构建）。"""

import os
import subprocess
import sys
from unittest.mock import patch

import main as app_main


def test_elevation_command_uses_python_executable_for_script():
    with patch.object(sys, "frozen", False, create=True):
        exe, params, workdir = app_main._build_elevation_command(["main.py", "--foo"])
    assert os.path.abspath(exe) == os.path.abspath(sys.executable)
    assert "main.py" in params
    assert "--foo" in params
    assert os.path.isdir(workdir)


def test_check_admin_rights_no_admin_and_uac_cancel_degrade_gracefully():
    assert app_main.check_admin_rights(["main.py", "--no-admin"]) == "degraded"

    if os.name == "nt":
        import ctypes
        with patch.object(ctypes.windll.shell32, "IsUserAnAdmin", return_value=0), \
                patch.object(ctypes.windll.shell32, "ShellExecuteW", return_value=5) as sh_exec:
            assert app_main.check_admin_rights(["main.py"]) == "degraded"
            assert sh_exec.call_args.args[1] == "runas"
            assert os.path.abspath(sh_exec.call_args.args[2]) == os.path.abspath(sys.executable)


def test_smoke_test_runs_without_utf8_flag():
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["QT_QPA_PLATFORM"] = "offscreen"
    env.pop("PYTHONUTF8", None)
    env.pop("PYTHONIOENCODING", None)
    proc = subprocess.run(
        [sys.executable, "main.py", "--smoke-test"],
        cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        env=env,
        capture_output=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
    out = proc.stdout.decode("utf-8", errors="replace")
    assert "SMOKE_IMPORTS_OK" in out


def test_build_exe_defaults_to_clean_data_without_personal_config():
    import importlib.util
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "build_exe.py"
    spec = importlib.util.spec_from_file_location("build_exe_mod", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    defaults = mod.parse_args([])
    assert defaults.include_local_data is False
    assert defaults.windowed is False
    assert defaults.outdir_tag == ""
    custom = mod.parse_args(["--include-local-data", "--windowed", "--outdir-tag", "v1.0.9-windows-x64"])
    assert custom.include_local_data is True
    assert custom.windowed is True
    assert custom.outdir_tag == "v1.0.9-windows-x64"


def test_release_workflow_triggers_only_on_semver_tags_and_builds_dual_os():
    from pathlib import Path

    wf = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "release.yml"
    assert wf.is_file()
    content = wf.read_text(encoding="utf-8")
    # 必须仅在推送 vX.Y.Z 版本标签时触发，绝不在普通 push / PR / 分支合并时误发版
    assert '"v[0-9]+.[0-9]+.[0-9]+"' in content
    assert "branches:" not in content
    assert "pull_request:" not in content
    assert "contents: write" in content
    assert "scripts/build_exe.py" in content
    assert "scripts/build_mac.py" in content
    assert "--include-local-data" not in content
    assert "SHA256SUMS.txt" in content
    assert "softprops/action-gh-release@v2" in content


def test_soak_probe_platform_metrics_non_negative():
    from core.soak_probe import _read_os_thread_count, _read_rss_mb, _read_win32_gui_handles

    pid = os.getpid()
    rss = _read_rss_mb(pid)
    threads = _read_os_thread_count(pid)
    gdi, usr = _read_win32_gui_handles()
    assert threads >= 1
    if os.name == "nt":
        assert rss > 1.0
        assert gdi >= 0 and usr >= 0
    elif sys.platform == "darwin":
        assert rss > 1.0
