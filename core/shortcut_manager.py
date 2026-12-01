"""快捷键规范化、校验和动作定义。"""

from collections import OrderedDict
import sys


SHORTCUT_ACTIONS = OrderedDict((
    ("start", "开始执行"),
    ("stop", "停止执行"),
    ("pause", "暂停 / 继续"),
    ("emergency_stop", "紧急停止"),
))

DEFAULT_SHORTCUTS = {
    "start": "F5",
    "stop": "F6",
    "pause": "F7",
    "emergency_stop": "ESC",
}

_MODIFIER_ORDER = ("CTRL", "ALT", "SHIFT", "META")
_MODIFIER_ALIASES = {
    "CONTROL": "CTRL",
    "CMD": "META",
    "COMMAND": "META",
    "WIN": "META",
    "WINDOWS": "META",
    "WINDOW": "META",
    "CTRL_L": "CTRL", "CTRL_R": "CTRL", "LCTRL": "CTRL", "RCTRL": "CTRL",
    "CONTROL_L": "CTRL", "CONTROL_R": "CTRL",
    "ALT_L": "ALT", "ALT_R": "ALT", "LALT": "ALT", "RALT": "ALT",
    "SHIFT_L": "SHIFT", "SHIFT_R": "SHIFT", "LSHIFT": "SHIFT", "RSHIFT": "SHIFT",
    "CMD_L": "META", "CMD_R": "META", "WINLEFT": "META", "WINRIGHT": "META",
}
_KEY_ALIASES = {
    "ESCAPE": "ESC",
    "RETURN": "ENTER",
    "PAGE_UP": "PAGEUP",
    "PAGE_DOWN": "PAGEDOWN",
    "INS": "INSERT",
    "DEL": "DELETE",
    "SPACEBAR": "SPACE",
    "PGUP": "PAGEUP", "PGDOWN": "PAGEDOWN", "PGDN": "PAGEDOWN",
    "CAPS_LOCK": "CAPSLOCK", "NUM_LOCK": "NUMLOCK", "SCROLL_LOCK": "SCROLLLOCK",
    "PRINT_SCREEN": "PRINTSCREEN", "PRINT": "PRINTSCREEN", "APPS": "MENU",
    "NUMENTER": "ENTER", "PLUS": "+", "COMMA": ",",
}

# These are existing application accelerators and step-list shortcuts.
APPLICATION_SHORTCUTS = {
    "CTRL+N", "CTRL+O", "CTRL+S", "CTRL+SHIFT+S", "CTRL+SHIFT+L",
    "CTRL+SHIFT+W", "CTRL+T", "CTRL+Z", "CTRL+Y", "CTRL+C", "CTRL+V",
    "CTRL+D", "CTRL+A", "DELETE", "ALT+F4", "ALT+F", "ALT+E", "ALT+C", "ALT+H",
}
SYSTEM_SHORTCUTS = {"ALT+TAB", "CTRL+ALT+DELETE", "META+L", "META+V"}
MODIFIERS = frozenset(_MODIFIER_ORDER)

# macOS Carbon HIToolbox kVK_ANSI_* 虚拟键码映射（解决 Option 组合键产生 ß/å 等死键字符及 `` ` `` vk=50 误判）
_MACOS_VK_TO_TOKEN = {
    0x00: "A", 0x01: "S", 0x02: "D", 0x03: "F", 0x04: "H", 0x05: "G", 0x06: "Z", 0x07: "X",
    0x08: "C", 0x09: "V", 0x0B: "B", 0x0C: "Q", 0x0D: "W", 0x0E: "E", 0x0F: "R", 0x10: "Y",
    0x11: "T", 0x12: "1", 0x13: "2", 0x14: "3", 0x15: "4", 0x16: "6", 0x17: "5", 0x18: "=",
    0x19: "9", 0x1A: "7", 0x1B: "-", 0x1C: "8", 0x1D: "0", 0x1E: "]", 0x1F: "O", 0x20: "U",
    0x21: "[", 0x22: "I", 0x23: "P", 0x25: "L", 0x26: "J", 0x27: "'", 0x28: "K", 0x29: ";",
    0x2A: "\\", 0x2B: ",", 0x2C: "/", 0x2D: "N", 0x2E: "M", 0x2F: ".", 0x32: "`",
}


def _canonical_token(value):
    if value == " ":
        return "SPACE"
    token = str(value).strip()
    if not token:
        raise ValueError("快捷键不能为空")
    token = token.replace("Key.", "").replace(" ", "").upper()
    token = _MODIFIER_ALIASES.get(token, token)
    token = _KEY_ALIASES.get(token, token)
    if token in _MODIFIER_ORDER:
        return token
    if len(token) == 1 and 33 <= ord(token) <= 126:
        return token
    if token.startswith("F") and token[1:].isdigit() and 1 <= int(token[1:]) <= 24:
        return token
    if token in {
        "ESC", "ENTER", "TAB", "SPACE", "BACKSPACE", "DELETE", "INSERT",
        "HOME", "END", "UP", "DOWN", "LEFT", "RIGHT", "PAGEUP", "PAGEDOWN",
        "CAPSLOCK", "NUMLOCK", "SCROLLLOCK", "PAUSE", "PRINTSCREEN", "MENU",
    }:
        return token
    raise ValueError(f"不支持的快捷键: {value}")


def normalize_key(value):
    """把步骤键名或 Pynput 键名规范化为内部 token。"""
    return _canonical_token(value)


def normalize_shortcut(value):
    """规范化为大写 token 组成的快捷键，例如 CTRL+F8 或 ESC。"""
    if value is None:
        raise ValueError("快捷键不能为空")
    text = str(value).strip()
    if not text:
        raise ValueError("快捷键不能为空")
    if "," in text and text != "," and not text.endswith("+,"):
        raise ValueError("不支持多段快捷键")
    if text == "+":
        parts = ["PLUS"]
    elif text.endswith("++"):
        parts = text[:-1].split("+")[:-1] + ["PLUS"]
    else:
        parts = text.split("+")
    tokens = [_canonical_token(part) for part in parts]
    modifiers = [token for token in tokens if token in _MODIFIER_ORDER]
    keys = [token for token in tokens if token not in _MODIFIER_ORDER]
    if len(keys) != 1:
        raise ValueError("快捷键必须包含一个主按键")
    if len(set(modifiers)) != len(modifiers):
        raise ValueError("快捷键不能重复包含修饰键")
    ordered_modifiers = [item for item in _MODIFIER_ORDER if item in modifiers]
    return "+".join(ordered_modifiers + keys)


def shortcut_tokens(shortcut):
    normalized = normalize_shortcut(shortcut)
    if normalized == "+":
        return ("+",)
    if normalized.endswith("++"):
        return tuple(normalized[:-1].split("+")[:-1]) + ("+",)
    return tuple(normalized.split("+"))


def _format_tokens(tokens):
    labels = {"CTRL": "Ctrl", "ALT": "Alt", "SHIFT": "Shift", "META": "Meta", "ESC": "Esc",
              "PAGEUP": "PgUp", "PAGEDOWN": "PgDown", "PRINTSCREEN": "Print",
              "CAPSLOCK": "CapsLock", "NUMLOCK": "NumLock", "SCROLLLOCK": "ScrollLock"}
    return "+".join(labels.get(token, token) for token in tokens)


def _swap_ctrl_meta_tokens(tokens):
    return [
        "META" if token == "CTRL" else ("CTRL" if token == "META" else token)
        for token in tokens
    ]


def display_shortcut(shortcut):
    """返回适合 Qt 标签和 QKeySequence 的显示文本。"""
    return _format_tokens(shortcut_tokens(shortcut))


def qt_sequence_string(shortcut, cocoa_platform=False):
    """返回传给 QKeySequence 的文本；macOS Cocoa 下对齐物理 Control(⌃) 与 Command(⌘)。"""
    tokens = list(shortcut_tokens(shortcut))
    if cocoa_platform:
        tokens = _swap_ctrl_meta_tokens(tokens)
    return _format_tokens(tokens)


def from_qt_portable_shortcut(portable_text, cocoa_platform=False):
    """将 QKeySequence(PortableText) 还原为物理修饰键一致的快捷键字符串。"""
    if not cocoa_platform or not portable_text:
        return portable_text
    try:
        tokens = _swap_ctrl_meta_tokens(shortcut_tokens(portable_text))
        return _format_tokens(tokens)
    except ValueError:
        return portable_text


def key_to_token(key):
    """把 Pynput 按键对象转换为内部 token。"""
    if hasattr(key, "name") and key.name:
        return normalize_key(key.name)
    vk = getattr(key, "vk", None)
    if sys.platform != "darwin" and isinstance(vk, int) and (65 <= vk <= 90 or 48 <= vk <= 57):
        return chr(vk)
    if hasattr(key, "char") and key.char:
        if len(key.char) == 1 and 1 <= ord(key.char) <= 26:
            return chr(ord(key.char) + 64)
        try:
            return normalize_key(key.char)
        except ValueError:
            if sys.platform != "darwin":
                raise
    if sys.platform == "darwin" and isinstance(vk, int) and vk in _MACOS_VK_TO_TOKEN:
        return _MACOS_VK_TO_TOKEN[vk]
    return normalize_key(str(key))


def normalize_mapping(mapping):
    if mapping is not None and not isinstance(mapping, dict):
        raise ValueError("快捷键配置必须是动作与按键的对应表")
    mapping = mapping or {}
    normalized = {}
    for action in SHORTCUT_ACTIONS:
        value = mapping.get(action, DEFAULT_SHORTCUTS[action])
        normalized[action] = normalize_shortcut(value)
    unknown = sorted(set(mapping) - set(SHORTCUT_ACTIONS))
    if unknown:
        raise ValueError(f"未知快捷键动作: {', '.join(unknown)}")
    return normalized


def validate_shortcuts(mapping, steps=None, loop_count=1):
    """返回规范化映射和冲突列表，不触碰文件或 GUI。"""
    normalized = normalize_mapping(mapping)
    conflicts = []
    seen = {}
    for action, shortcut in normalized.items():
        if shortcut in seen:
            conflicts.append({"kind": "duplicate", "action": action,
                              "other_action": seen[shortcut], "shortcut": shortcut})
        else:
            seen[shortcut] = action
        if shortcut in APPLICATION_SHORTCUTS or shortcut in SYSTEM_SHORTCUTS:
            conflicts.append({"kind": "application", "action": action, "shortcut": shortcut})

    for index, step in enumerate(steps or []):
        if not isinstance(step, dict) or not step.get("enabled", True):
            continue
        for action, shortcut in normalized.items():
            if step_conflicts(step, shortcut_tokens(shortcut), loop_count):
                conflicts.append({"kind": "step", "action": action,
                                  "shortcut": shortcut, "step_index": index,
                                  "description": step.get("description", f"步骤 {index + 1}")})
    return normalized, conflicts


def _tokens(keys):
    result = set()
    for key in keys:
        try:
            result.add(normalize_key(key))
        except ValueError:
            pass  # 未支持的输入键不可能等于已经校验的控制键。
    return result


def _key_domain(key, config, loop_count):
    values = {key}
    if not config.get("enabled") or loop_count == 1:
        return values
    low, high = config.get("range_min", 0), config.get("range_max", 9)
    kind = config.get("type")
    if kind == "function_key":
        values.update(f"F{i}" for i in range(1, 13) if low <= i <= high)
    elif kind == "letter":
        chars = "abcdefghijklmnopqrstuvwxyz" if config.get("case") == "lower" else "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        values.update(char for char in chars if low <= ord(char) <= high)
    elif kind == "number":
        values.update(str(i) for i in range(10) if low <= i <= high)
    return values


def step_conflicts(step, chord, loop_count=1):
    """检查可能发送的键；步进/随机输入按可达范围保守检查。"""
    required, primary = set(chord[:-1]), chord[-1]
    if step.get("type") == "text":
        text = step.get("text", "")
        # 非 ASCII 文本和 Win32 后端包含 Ctrl+V；应用已保留该快捷键。
        if primary == "ENTER" and not required and step.get("auto_enter"):
            return True
        if required - {"SHIFT"}:
            return False
        if step.get("use_random") or step.get("increment_config", {}).get("text", {}).get("enabled"):
            return len(primary) == 1 or primary in {"TAB", "ENTER", "SPACE"}
        chars = text.replace("\n", "\r")
        typed = _tokens({"\r": "ENTER", "\t": "TAB"}.get(char, char) for char in chars)
        return primary in typed
    if step.get("type") != "keyboard":
        return False
    keys = step.get("keys", [])
    inc = step.get("increment_config", {})
    configs = inc.get("keyboard", {}) if inc.get("enabled") else {}
    raw_domains = [_key_domain(key, configs.get(f"key_{i}", {}), loop_count)
                   for i, key in enumerate(keys)]
    domains = [_tokens(values) for values in raw_domains]
    mode = step.get("action_mode", "同时按下")
    if mode == "长按":
        domains = domains[:1]
    if mode != "同时按下":
        # 顺序和切换按键逐个释放，仅大写字母可能临时使用 Shift。
        return any(primary in domain and (not required or required == {"SHIFT"}
                   and any(len(k) == 1 and k.isupper() for k in raw_domains[i]))
                   for i, domain in enumerate(domains))
    all_keys = set().union(*domains) if domains else set()
    if set(chord).issubset(all_keys):
        return True
    held = set()
    for index, domain in enumerate(domains):
        # 组合键逐个按下，普通键先于修饰键时不会倒序触发快捷键。
        if primary in domain and required.issubset(held & MODIFIERS):
            return True
        if configs.get(f"key_{index}", {}).get("hold_enabled", True):
            held.update(domain)
    return False


class ShortcutConflictError(RuntimeError):
    """发送系统输入前发现与当前控制快捷键冲突。"""
