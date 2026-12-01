# macOS 运行、权限配置与原生打包指南 (macOS Guide & Handoff)

本文档说明在 macOS（Apple Silicon M1–M4 `arm64` 及 Intel `x86_64`）上运行、验证与打包 **自动模拟鼠标键盘程序** 的完整流程。

---

## 1. 必读：macOS 系统隐私与权限说明（TCC）

macOS 对任何鼠标/键盘模拟与全局热键监听实行系统级隐私门禁（TCC）。首次运行源码（终端/IDE）或打包后的 `自动模拟鼠标键盘程序.app` 时，请打开：

**系统设置 (System Settings) → 隐私与安全性 (Privacy & Security)**，在以下两项中将本程序（或运行源码时的 `Terminal` / `iTerm` / IDE）添加并打开开关：

1. **辅助功能 (Accessibility)** — 允许发送鼠标点击、移动与键盘按键事件；
2. **输入监控 (Input Monitoring)** — 允许监听全局开始/暂停/停止热键（默认 `F5` / `F6` / `F7` / `Esc`）。

> **MacBook 功能键提示**：MacBook 顶部 `F5` / `F6` / `F7` 默认可能映射为听写/专注模式/媒体键。你可以按住 `Fn + F5` 触发，或在软件菜单 **编辑 → 自定义快捷键...** 中改为 `Ctrl+F8`、`Alt+S` 等顺手组合。

### 首次打开下载的 `.app` 提示“无法验证开发者 / 已损坏”怎么办？

开源构建未附带付费 Apple Developer ID 公证时，浏览器下载的文件会带有 `com.apple.quarantine` 隔离属性。只需双击随包附带的 **`首次打开修复权限.command`**，或在终端执行：

```bash
xattr -cr "自动模拟鼠标键盘程序.app"
```

---

## 2. 从源码快速运行与开发验证

请确保使用与芯片架构一致的原生 Python 3.11 或 3.12（Apple Silicon 上 `python3 -c "import platform; print(platform.machine())"` 应输出 `arm64`）：

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip setuptools wheel
python3 -m pip install -r requirements-dev.txt

# 1. 运行入口冒烟检查
QT_QPA_PLATFORM=offscreen python3 -X utf8 main.py --smoke-test

# 2. 运行全量隔离自动化测试套件（不触碰真实桌面键鼠）
PYTHONDONTWRITEBYTECODE=1 QT_QPA_PLATFORM=offscreen python3 -X utf8 -m pytest -q

# 3. 启动真实 macOS 图形界面
python3 -X utf8 main.py
```

也可以直接双击 `scripts/mac一键启动.command` 自动创建 `.venv` 并启动界面。

---

## 3. 在 macOS 本机打包 `.app` / `.dmg` / `.zip` 成品

```bash
source .venv/bin/activate
python3 -X utf8 scripts/build_mac.py
```

脚本会自动完成以下全部工作，输出到 `dist/v<版本号>-macos-<架构>/`：

1. 使用 Pillow + `iconutil` 将 `app_icon.ico` 自动转换为高清 Retina `app_icon.icns`；
2. 调用 PyInstaller 构建 `自动模拟鼠标键盘程序.app`（`--windowed`）；
3. 注入 `Info.plist` 高分屏 `NSHighResolutionCapable` 与 `NSAppleEventsUsageDescription` 声明；
4. 执行 `codesign --force --deep --sign -` 特签（Apple Silicon 芯片运行必需）；
5. 使用 `ditto` 打包保留符号链接的 `.zip`，使用 `hdiutil` 生成 `.dmg` 安装包，并输出含 SHA-256 的 `版本信息.txt`。

打包完成后可执行冻结态冒烟验收：

```bash
QT_QPA_PLATFORM=offscreen ./dist/v*-macos-*/自动模拟鼠标键盘程序.app/Contents/MacOS/自动模拟鼠标键盘程序 --smoke-test
```

---

## 4. 已实现的跨平台兼容架构摘要

- **平台模块** `core/platform_macos.py`：
  - `move_to_macos_trash()`：安全移入 `~/.Trash`（重名自动加时间戳，严守零永久删除原则）；
  - `set_macos_clipboard_text()` / `execute_macos_text_action()`：原生 `pbcopy` 剪贴板 + `Command+V` 整段粘贴与 `pynput` Unicode/中文逐字输入（支持暂停与急停中断）；
  - `get_macos_foreground_window_origin()` / `get_macos_screen_center()`：通过 `osascript`（System Events）与 Qt Screen 读取窗口与屏幕坐标；
  - `check_macos_accessibility()`：通过 `ApplicationServices.framework` 的 `AXIsProcessTrusted()` 检测辅助功能授权并在未授权时于状态栏给出引导。
- **`.app` 数据存储** `core/config_paths.py`：`.app` 位于普通可写文件夹时使用同级 `data/`（便携模式）；拖入 `/Applications` 或处于只读挂载目录时自动使用 `~/Library/Application Support/AutoSimulator/自动模拟鼠标键盘程序/data`。
- **按键兼容** `core/backends/pynput_backend.py` & `pyautogui_backend.py`：兼容 macOS 缺失 `Key.insert`/`Key.menu` 等枚举，并将 `cmd`/`command`/`meta` 映射至原生 `Command ⌘` 键。
