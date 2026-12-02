# 🖱️⌨️ 自动模拟鼠标键盘程序 (AutoSimulator)

一个面向 **Windows 与 macOS** 的开源可视化桌面自动化工具，支持鼠标、键盘、文本输入、循环步进、随机间隔与自定义全局快捷键的编排与回放。

---

## ✨ 功能特性

- **鼠标自动化**
  - 左键 / 右键 / 中键：单击（支持多次点击）、双击、按下、释放、**长按（按住指定时长后自动释放，取消/异常必松开）**
  - 鼠标移动、拖拽操作（支持相对移动与平滑移动）、上下左右四向滚轮
  - 4 种坐标模式：**绝对坐标、相对屏幕中心、相对当前位置、相对活动窗口** + 屏幕拾取器（支持多显示器） + **「🎯 测试定位」一键移鼠与红圈靶心预览（智能避让遮挡）**
  - 鼠标修饰键支持（Ctrl / Shift / Alt），异常或取消自动释放防卡键
  - 详情面板参数按当前动作动态显示，避免误填无关参数
- **键盘自动化**
  - 支持单键、同时按下组合键、顺序按下、长按、切换按键
  - 支持固定间隔与**随机区间间隔**（每次输入后重新抽样）
  - 支持按循环递增按键（数字 / 字母 / 功能键 F1–F12）与重复次数递增
- **文本输入**
  - 支持中英文、符号、模拟打字效果（固定或随机字符间隔）与自动回车
  - 内置剪贴板竞争重试与可中断等待；支持固定文本智能步进与 10 类随机文本生成
- **步骤管理与可靠性保障**
  - 多步骤列表切换、拖拽排序、复制/粘贴、**批量编辑**、**导入/导出 JSON**、步骤级**撤销/重做（Ctrl+Z / Ctrl+Y）**
  - 全局快捷键（默认 `F5` 开始 / `F6` 停止 / `F7` 暂停 / `Esc` 紧急停止），支持自定义并自动阻止与步骤或系统快捷键冲突
  - 执行可即时中断与暂停（暂停期间冻结剩余计时），循环模式错误不中断作业并在结束后汇总报告
  - **便携持久化**：运行数据统一存放在程序目录 `data/` 下，采用原子事务写入与单文件滚动 `.bak` 备份，支持一键恢复上一版配置
  - 亮色 / 暗色主题切换（`Ctrl+T`）

---

## 🚀 快速开始

### 环境要求

- **操作系统**：Windows 10 / 11，macOS 11+（支持 Apple Silicon M1–M4 `arm64` 与 Intel `x86_64`，详见 [MACOS_GUIDE.md](MACOS_GUIDE.md)）
- **Python**：3.9 – 3.12（推荐 3.11）

### 安装依赖

```bash
pip install -r requirements.txt
```

如需运行自动化测试或本地打包，请安装开发依赖：

```bash
pip install -r requirements-dev.txt
```

### 运行程序

```bash
# 默认启动（尝试请求管理员权限以支持操作提权窗口；取消 UAC 会自动降级为普通权限）
python main.py

# 明确以普通权限启动（不弹 UAC）
python main.py --no-admin

# 使用 Windows 启动脚本（自动探测 venv / conda / 系统 Python）
scripts\启动程序.bat
```

首次使用可通过菜单 **文件 → 导入项目** 加载示例步骤文件 [`examples/demo_steps.json`](examples/demo_steps.json)。

---

## 🎮 默认快捷键

| 快捷键 | 功能 | 说明 |
|---|---|---|
| `F5` | 开始执行 | 支持全局触发，可在“自定义快捷键”中修改 |
| `F6` | 停止执行 | 即时中止等待并安全释放按住的键/鼠标 |
| `F7` | 暂停 / 继续 | 暂停期间冻结剩余计时并暂停倒计时 |
| `Esc` | 紧急停止 | 窗口失焦时同样可用 |
| `Ctrl+S` | 保存当前步骤与配置 | 自动提交焦点输入框数值 |
| `Ctrl+Z` / `Ctrl+Y` | 撤销 / 重做 | 覆盖增删改移动、批量编辑与导入 |
| `Ctrl+O` | 导入步骤 JSON | 从外部 JSON 导入步骤列表 |
| `Ctrl+T` | 切换亮色 / 暗色主题 | 实时生效 |

---

## 📁 项目结构

```text
.
├── main.py                      # 程序入口（UTF-8 控制台适配、提权与降级、便携数据初始化）
├── app_icon.ico                 # 应用图标
├── requirements.txt             # 运行时依赖
├── requirements-dev.txt         # 测试与打包依赖
├── pytest.ini                   # 隔离安全测试套件配置
├── core/                        # 核心业务层（无界面依赖）
│   ├── engine_core.py           # 自动化执行引擎（线程控制、相对坐标、修饰键、长按、暂停冻结）
│   ├── engine_increment.py      # 键盘与文本循环递增调度
│   ├── backends/                # 三套系统输入后端（pyautogui / pynput / win32api）
│   ├── config_manager.py        # 配置与多步骤列表管理（防重命名碰撞、JSON 校验、回收站保护）
│   ├── config_paths.py          # 便携 data/ 目录解析与只复制迁移
│   ├── config_transaction.py    # 原子替换事务与单文件滚动 .bak 备份
│   ├── global_hotkey_listener.py# 线程安全全局快捷键监听（含幽灵修饰键自动清理）
│   ├── macos_hotkey_tap.py      # macOS 纯 Quartz 硬件键码热键监听（零 HIToolbox 接触）
│   ├── platform_macos.py        # macOS 废纸篓、剪贴板、窗口坐标与辅助功能权限适配
│   ├── shortcut_manager.py      # 快捷键规范化与步骤冲突检测
│   ├── shortcut_store.py        # 快捷键专用安全存储
│   ├── input_interval.py        # 固定/随机输入间隔计算
│   ├── random_text_engine.py    # 随机文本生成引擎
│   ├── text_increment_engine.py # 文本智能识别与步进引擎
│   ├── window_locator.py        # 跨平台外部目标活动窗口定位器（排除本进程与隐形系统窗）
│   ├── soak_probe.py            # 按需激活的非侵入式长稳挂机采样探针（MKS_SOAK_RUN_SECONDS）
│   └── version.py               # 唯一版本号来源
├── gui/                         # PyQt5 图形界面层
│   ├── main_window.py           # 主窗口、菜单、导入导出与退出安全收尾
│   ├── simple_control_panel.py  # 左侧执行控制、循环设置与零漂移倒计时面板
│   ├── step_manager_core.py     # 步骤列表管理、撤销栈与批量编辑入口
│   ├── step_manager_lists.py    # 多步骤列表切换与防丢失保存
│   ├── step_detail_panel.py     # 右侧步骤参数详情编辑面板
│   ├── batch_edit_dialog.py     # 批量编辑对话框
│   ├── mouse_control.py         # 鼠标操作控件（按动作动态显隐参数）
│   ├── keyboard_control.py      # 键盘序列与按键网格控件
│   ├── text_control.py          # 文本输入与随机生成配置控件
│   ├── screen_position.py       # 多屏坐标拾取、相对位置与「🎯 测试定位」控件
│   ├── position_preview.py      # 穿透式红圈靶心与高分屏自适应坐标气泡浮层
│   ├── increment_config*.py     # 循环步进配置面板
│   ├── shortcut_dialog.py       # 自定义快捷键录入对话框
│   ├── save_scheduler.py        # 防抖保存调度器
│   └── theme_manager.py         # 亮色/暗色主题与安全信号订阅
├── examples/                    # 示例步骤配置
├── scripts/                     # 启动与打包脚本
├── tools/                       # 审计与发布辅助工具
├── tests/                       # 自动化回归测试套件（全部沙盒隔离，不触碰真实键鼠）
└── .github/workflows/ci.yml     # GitHub Actions 持续集成配置
```

---

## 🧪 测试与开发

项目测试套件默认在离屏 Qt + 临时目录沙盒下运行，**不会向操作系统发送真实键鼠事件，也不会写入用户配置**：

```bash
# 运行全部安全自动化测试
set QT_QPA_PLATFORM=offscreen
python -X utf8 -m pytest

# 运行入口冒烟测试
python main.py --smoke-test
```

详细贡献规范请参阅 [CONTRIBUTING.md](CONTRIBUTING.md)。

---

## 📦 打包为独立可执行成品 (Windows EXE / macOS DMG)

```bash
# Windows 开源/公开发布（默认生成干净空 data/，绝不包含本机个人配置）
python -X utf8 scripts/build_exe.py

# Windows 仅限个人便携使用（显式包含本机 data/）
python -X utf8 scripts/build_exe.py --include-local-data

# macOS 原生构建 .app / .dmg / .zip（需在 macOS 或 GitHub Actions macOS Runner 运行）
python3 -X utf8 scripts/build_mac.py
```

构建产物按版本号输出在 `dist/v<版本号>/`（macOS 为 `dist/v<版本号>-macos-<架构>/`）目录，附带 `版本信息.txt`（含 SHA-256 校验值），同版本已存在时拒绝静默覆盖。macOS 权限配置与打包详情请参阅 [MACOS_GUIDE.md](MACOS_GUIDE.md)。

> **关于 Windows Smart App Control / SmartScreen 提示**：自行本地构建的未签名 EXE 可能被 Windows 拦截；公开分发建议结合 GitHub Actions 与可信代码签名服务（如 SignPath Foundation）签名后发布。

---

## 📄 开源许可证与合规说明

本项目基于 **PyQt5** 开发，遵循 **[GNU General Public License v3.0 (GPL-3.0)](LICENSE)** 开源协议发布。
