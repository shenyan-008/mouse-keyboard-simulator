#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理器
"""

import os
import sys
import json
import re
from copy import deepcopy
from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import QMessageBox
from core.config_transaction import (
    ConfigTransactionError, list_backups, restore_backup, save_json,
    save_json_transaction,
)
from core.config_paths import default_config_dir, default_config_file

class ConfigManager(QObject):
    """配置管理器"""
    
    config_loaded = pyqtSignal(dict)
    config_saved = pyqtSignal()
    config_error = pyqtSignal(str)
    
    def __init__(self, config_file=None, config_dir=None):
        super().__init__()
        self.config_file = str(config_file) if config_file is not None else str(default_config_file())
        self.config_dir = str(config_dir) if config_dir is not None else str(default_config_dir())
        self.default_config = self._get_default_config()
        self.last_load_used_backup = False
        
        # 确保配置目录存在
        if not os.path.exists(self.config_dir):
            os.makedirs(self.config_dir)
        
    def save_shortcuts(self, mapping):
        from core.shortcut_store import save_shortcuts
        try:
            return save_shortcuts(self.config_file, mapping)
        except (OSError, ValueError, TypeError) as exc:
            self.config_error.emit(f"快捷键保存失败: {exc}")
            return False

    def read_step_lists(self):
        """仅用于冲突提示，禁止经 get_step_lists 触发迁移/自动保存。"""
        result = {}
        if os.path.isdir(self.config_dir):
            for filename in sorted(os.listdir(self.config_dir)):
                if filename.endswith(".json"):
                    file_path = os.path.join(self.config_dir, filename)
                    try:
                        with open(file_path, encoding="utf-8-sig") as stream:
                            data = json.load(stream)
                        if not isinstance(data, dict):
                            continue
                        steps = data.get("steps", [])
                        if not isinstance(steps, list):
                            continue
                        result[data.get("list_name") or filename[:-5]] = steps
                    except (OSError, ValueError, TypeError):
                        continue
        return result

    def _get_default_config(self):
        """获取默认配置"""
        return {
            "version": "1.0",
            "window": {
                "geometry": [100, 100, 1200, 800],
                "maximized": False
            },
            "automation": {
                "default_delay": 1.0,
                "preferred_library": "pyautogui",
                "failsafe_enabled": True,
                "pause_between_actions": 0.1
            },
            "ui": {
                "auto_save": True,
                "show_tooltips": True,
                "theme": "default",
                "shortcuts": {
                    "start": "F5",
                    "stop": "F6",
                    "pause": "F7",
                    "emergency_stop": "ESC"
                }
            },
            # 默认操作设置
            "default_settings": {
                "mouse": {
                    "action": "左键单击",
                    "pre_delay": 1.0,
                    "post_delay": 1.0,
                    "hold_duration": 0.0
                },
                "keyboard": {
                    "pre_delay": 0.5,
                    "post_delay": 0.5,
                    "key_interval": 0.1,
                    "hold_duration": 0.1
                },
                "text": {
                    "simulate_typing": True,
                    "text_interval": 0.1,
                    "auto_enter": True,
                    "pre_delay": 1.0,
                    "post_delay": 1.0
                }
            },
            "steps": [],  # 保持向后兼容
            "step_lists": {
                "我的步骤1": []
            },
            "current_step_list": "我的步骤1",
            "recent_projects": []
        }
        
    def _read_config_json(self, path):
        """读取 JSON 对象；主文件损坏或结构非法时回退到同名单份 .bak。返回 (data, used_backup)。"""
        backup_path = f"{path}.bak"
        try:
            with open(path, 'r', encoding='utf-8-sig') as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("配置文件根节点必须是 JSON 对象")
            return data, False
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            if not os.path.exists(backup_path):
                raise
            try:
                with open(backup_path, 'r', encoding='utf-8-sig') as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    raise ValueError("备份文件根节点必须是 JSON 对象")
            except (OSError, ValueError, json.JSONDecodeError) as backup_exc:
                self.config_error.emit(
                    f"配置文件和上一版备份都无法读取: {exc}; {backup_exc}")
                raise exc
            self.config_error.emit(f"配置文件读取失败，已回退到上一版备份: {exc}")
            return data, True

    def load_config(self):
        """加载配置；主文件损坏或缺失时回退到 config.json.bak。"""
        self.last_load_used_backup = False
        backup_path = f"{self.config_file}.bak"
        if not os.path.exists(self.config_file) and not os.path.exists(backup_path):
            # 配置文件不存在，返回默认配置
            self.config_loaded.emit(self.default_config)
            return self.default_config
        try:
            config, used_backup = self._read_config_json(self.config_file)
            self.last_load_used_backup = used_backup
            # 合并默认配置（确保新版本的配置项存在）
            merged_config = self._merge_config(self.default_config, config)
            self.config_loaded.emit(merged_config)
            return merged_config
        except Exception as e:
            error_msg = f"加载配置文件失败: {e}"
            self.config_error.emit(error_msg)
            return self.default_config
            
    def save_config(self, config):
        """保存配置"""
        try:
            # 创建配置目录（如果不存在）
            config_dir = os.path.dirname(os.path.abspath(self.config_file))
            if config_dir and not os.path.exists(config_dir):
                os.makedirs(config_dir)
                
            save_json(self.config_file, config)
            self.config_saved.emit()
            return True
        except (OSError, TypeError, ValueError, ConfigTransactionError) as e:
            error_msg = f"保存配置文件失败: {e}"
            self.config_error.emit(error_msg)
            return False

    def list_config_backups(self):
        """列出主配置历史备份，读取不产生副作用。"""
        return [str(path) for path in list_backups(self.config_file)]

    def list_step_list_backups(self, list_name):
        """列出指定步骤列表的历史备份。"""
        return [str(path) for path in list_backups(self._get_step_list_config_path(list_name))]

    def restore_step_list_backup(self, list_name, backup_path):
        """显式恢复步骤列表历史，主配置和步骤文件一起提交。"""
        try:
            with open(backup_path, encoding="utf-8") as stream:
                old = json.load(stream)
            if not isinstance(old, dict) or not isinstance(old.get("steps"), list):
                raise ValueError("备份不是有效步骤列表")
            return self.save_step_list(list_name, old["steps"])
        except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
            self.config_error.emit(f"步骤列表恢复失败: {exc}")
            return False

    def restore_config_backup(self, backup_path):
        """显式恢复指定主配置备份；不会自动选择或覆盖历史。"""
        try:
            result = restore_backup(self.config_file, backup_path)
            if result:
                self.config_saved.emit()
            return result
        except (OSError, TypeError, ValueError, ConfigTransactionError) as exc:
            self.config_error.emit(f"恢复配置失败: {exc}")
            return False
            
    def _merge_config(self, default, loaded):
        """合并配置（确保所有默认项都存在）"""
        merged = default.copy()
        
        for key, value in loaded.items():
            if key in merged:
                if isinstance(value, dict) and isinstance(merged[key], dict):
                    # 对于step_lists，直接使用加载的值，不合并默认值
                    if key == "step_lists":
                        merged[key] = value
                    else:
                        # 递归合并字典
                        merged[key] = self._merge_config(merged[key], value)
                else:
                    merged[key] = value
            else:
                # 新的配置项
                merged[key] = value
                
        return merged
        
    def get_config_value(self, key_path, default=None):
        """获取配置值（支持点号分隔的路径）"""
        config = self.load_config()
        
        keys = key_path.split('.')
        current = config
        
        try:
            for key in keys:
                current = current[key]
            return current
        except (KeyError, TypeError):
            return default
            
    def set_config_value(self, key_path, value):
        """设置配置值（支持点号分隔的路径）"""
        config = self.load_config()
        
        keys = key_path.split('.')
        current = config
        
        # 导航到最后一级的父级
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
            
        # 设置最终值
        current[keys[-1]] = value
        
        return self.save_config(config)
        
    def reset_config(self):
        """重置配置为默认值"""
        try:
            return self.save_config(self.default_config)
            
        except Exception as e:
            error_msg = f"重置配置失败: {e}"
            self.config_error.emit(error_msg)
            return False
            
            
    def add_recent_project(self, project_path):
        """添加最近使用的项目"""
        config = self.load_config()
        recent_projects = config.get("recent_projects", [])
        
        # 移除已存在的项目（避免重复）
        if project_path in recent_projects:
            recent_projects.remove(project_path)
            
        # 添加到列表开头
        recent_projects.insert(0, project_path)
        
        # 限制最近项目数量
        max_recent = 10
        if len(recent_projects) > max_recent:
            recent_projects = recent_projects[:max_recent]
            
        config["recent_projects"] = recent_projects
        return self.save_config(config)
        
    def get_recent_projects(self):
        """获取最近使用的项目列表（只读，不产生写盘副作用）。"""
        config = self.load_config()
        recent_projects = config.get("recent_projects", [])
        if not isinstance(recent_projects, list):
            return []
        return [project for project in recent_projects if isinstance(project, str) and os.path.exists(project)]
        
    def clear_recent_projects(self):
        """清空最近使用的项目列表"""
        return self.set_config_value("recent_projects", [])
    
    _WINDOWS_RESERVED_NAMES = frozenset({
        "CON", "PRN", "AUX", "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    })

    def _sanitize_filename(self, filename):
        """
        将步骤列表名称转换为安全的文件名
        支持中文、日文、英文等多语言字符，同时过滤 Windows 非法字符与保留设备名。
        """
        # 移除控制字符与 Windows 文件名不允许的字符
        safe_name = re.sub(r'[\x00-\x1f<>:"/\\|?*]', '_', str(filename))
        
        # 移除开头和结尾的空格和点号
        safe_name = safe_name.strip(' .')
        
        # 如果文件名为空或只有无效字符，使用默认名称
        if not safe_name:
            safe_name = "步骤列表"

        # 避免命中 Windows 保留设备名（如 CON、NUL、COM1、LPT1）
        if safe_name.upper().split('.')[0] in self._WINDOWS_RESERVED_NAMES:
            safe_name = f"list_{safe_name}"
            
        # 限制文件名长度（Windows路径限制）
        if len(safe_name) > 100:
            safe_name = safe_name[:100].rstrip(' .') or "步骤列表"
            
        return safe_name

    @staticmethod
    def _paths_same_file(path_a, path_b):
        """判断两个路径在当前操作系统上是否指向同一文件（Windows 下忽略大小写）。"""
        return os.path.normcase(os.path.abspath(path_a)) == os.path.normcase(os.path.abspath(path_b))

    def _find_filename_collision(self, target_name, existing_names, exclude=None):
        """检查目标列表名清洗后的文件路径是否与现有其他列表冲突。"""
        target_path = self._get_step_list_config_path(target_name)
        for existing in existing_names:
            if exclude is not None and existing == exclude:
                continue
            if self._paths_same_file(target_path, self._get_step_list_config_path(existing)):
                return existing
        return None
    
    def _get_step_list_config_path(self, list_name):
        """获取步骤列表对应的配置文件路径"""
        safe_filename = self._sanitize_filename(list_name)
        return os.path.join(self.config_dir, f"{safe_filename}.json")
    
    def _load_step_list_config(self, list_name):
        """加载指定步骤列表的配置文件；损坏或结构非法时回退到同名 .bak。"""
        config_path = self._get_step_list_config_path(list_name)

        def _validate_step_obj(obj):
            if not isinstance(obj, dict) or not isinstance(obj.get("steps", []), list):
                raise ValueError("步骤列表配置结构非法")
            return obj

        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8-sig') as f:
                    return _validate_step_obj(json.load(f))
            except Exception as e:
                backup_path = f"{config_path}.bak"
                if os.path.exists(backup_path):
                    try:
                        with open(backup_path, 'r', encoding='utf-8-sig') as f:
                            data = _validate_step_obj(json.load(f))
                        self.config_error.emit(
                            f"步骤列表 {list_name} 读取失败，已回退到上一版备份: {e}")
                        return data
                    except Exception as backup_exc:
                        print(f"步骤列表备份读取失败 {list_name}: {backup_exc}")
                self.config_error.emit(f"加载步骤列表 {list_name} 失败: {e}")
                print(f"加载步骤列表配置失败 {list_name}: {e}")
                return {"steps": [], "created_time": "", "modified_time": "", "list_name": list_name}
        
        # 如果文件不存在，返回默认配置
        from datetime import datetime
        current_time = datetime.now().isoformat()
        return {
            "steps": [],
            "created_time": current_time,
            "modified_time": current_time,
            "list_name": list_name
        }
    
    def _save_step_list_config(self, list_name, config_data):
        """保存指定步骤列表的配置文件"""
        config_path = self._get_step_list_config_path(list_name)
        
        try:
            # 更新修改时间
            from datetime import datetime
            config_data["modified_time"] = datetime.now().isoformat()
            config_data["list_name"] = list_name
            
            save_json(config_path, config_data)
            return True
        except (OSError, TypeError, ValueError, ConfigTransactionError) as e:
            print(f"保存步骤列表配置失败 {list_name}: {e}")
            return False
    
    def _delete_step_list_config(self, list_name):
        """删除指定步骤列表的配置文件"""
        config_path = self._get_step_list_config_path(list_name)
        
        try:
            if os.path.exists(config_path) and not self._move_to_recycle_bin(config_path):
                return False
            return True
        except Exception as e:
            print(f"删除步骤列表配置失败 {list_name}: {e}")
            return False

    @staticmethod
    def _move_to_recycle_bin(path):
        """将文件移入系统回收站/废纸篓；失败时不改变文件。"""
        if not os.path.exists(path):
            return True
        if sys.platform == "darwin":
            from core.platform_macos import move_to_macos_trash
            return move_to_macos_trash(path)
        if os.name != "nt":
            return False
        import ctypes

        class SHFILEOPSTRUCT(ctypes.Structure):
            _fields_ = [
                ("hwnd", ctypes.c_void_p),
                ("wFunc", ctypes.c_uint),
                ("pFrom", ctypes.c_wchar_p),
                ("pTo", ctypes.c_wchar_p),
                ("fFlags", ctypes.c_ushort),
                ("fAnyOperationsAborted", ctypes.c_int),
                ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", ctypes.c_wchar_p),
            ]

        operation = SHFILEOPSTRUCT()
        operation.wFunc = 3  # FO_DELETE
        operation.pFrom = os.path.abspath(path) + "\0\0"
        operation.fFlags = 0x0040 | 0x0010  # FOF_ALLOWUNDO | FOF_NOCONFIRMATION
        result = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(operation))
        return result == 0 and not operation.fAnyOperationsAborted
    
    def _rename_step_list_config(self, old_name, new_name):
        """重命名步骤列表对应的配置文件"""
        old_path = self._get_step_list_config_path(old_name)
        new_path = self._get_step_list_config_path(new_name)
        
        try:
            if os.path.exists(old_path):
                # 加载旧配置
                config_data = self._load_step_list_config(old_name)
                # 更新列表名称
                config_data["list_name"] = new_name
                # 先写入并校验新文件；旧文件由调用方在主配置提交后移入回收站。
                if not self._save_step_list_config(new_name, config_data):
                    return False
            return True
        except Exception as e:
            print(f"重命名步骤列表配置失败 {old_name} -> {new_name}: {e}")
            return False
    
    def _scan_existing_step_configs(self):
        """扫描configs目录中现有的步骤配置文件"""
        existing_configs = []
        
        if not os.path.exists(self.config_dir):
            return existing_configs
            
        try:
            for filename in os.listdir(self.config_dir):
                if filename.endswith('.json'):
                    # 从文件名中提取步骤列表名称
                    config_path = os.path.join(self.config_dir, filename)
                    try:
                        with open(config_path, 'r', encoding='utf-8') as f:
                            config_data = json.load(f)
                            list_name = config_data.get('list_name')
                            if list_name:
                                existing_configs.append(list_name)
                    except Exception as e:
                        print(f"读取配置文件失败 {filename}: {e}")
                        continue
        except Exception as e:
            print(f"扫描配置目录失败: {e}")
            
        return existing_configs
        
    def get_step_lists(self):
        """获取所有步骤列表；读取不会创建、迁移或保存文件。"""
        config = self.load_config()
        step_lists = deepcopy(config.get("step_lists", {}))

        if not step_lists:
            for list_name in self._scan_existing_step_configs():
                step_config = self._load_step_list_config(list_name)
                step_lists[list_name] = deepcopy(step_config.get("steps", []))

        if not step_lists and config.get("steps"):
            step_lists = {"我的步骤1": deepcopy(config["steps"])}
        if not step_lists:
            step_lists = {"我的步骤1": []}
        return step_lists
        
    def get_current_step_list_name(self):
        """获取当前选中的步骤列表名称"""
        config = self.load_config()
        return config.get("current_step_list", "我的步骤1")
        
    def set_current_step_list(self, list_name, persist=True):
        """设置当前选中的步骤列表；加载阶段可用 persist=False 避免写盘。"""
        if not persist:
            return True
        return self.set_config_value("current_step_list", list_name)
        
    def get_step_list(self, list_name):
        """获取指定名称的步骤列表"""
        # 从独立的配置文件加载步骤
        step_config = self._load_step_list_config(list_name)
        return step_config.get("steps", [])
        
    def save_step_list(self, list_name, steps):
        """保存指定名称的步骤列表"""
        step_config = self._load_step_list_config(list_name)
        step_config["steps"] = deepcopy(steps)
        step_config["list_name"] = list_name
        config = self.load_config()
        if "step_lists" not in config:
            config["step_lists"] = {}
        config["step_lists"][list_name] = deepcopy(steps)
        try:
            save_json_transaction([
                (self.config_file, config),
                (self._get_step_list_config_path(list_name), step_config),
            ])
            self.config_saved.emit()
            return True
        except (OSError, TypeError, ValueError, ConfigTransactionError) as exc:
            self.config_error.emit(f"步骤列表保存失败: {exc}")
            return False
        
    def create_new_step_list(self, list_name=None):
        """创建新的步骤列表（检查重名与文件名碰撞，主配置与列表文件原子事务提交）。"""
        config = self.load_config()
        step_lists = deepcopy(config.get("step_lists", {}))
        existing_configs = self._scan_existing_step_configs()
        all_existing_names = set(existing_configs) | set(step_lists.keys())

        if list_name is None:
            base_name = "我的步骤"
            counter = 1
            while (
                f"{base_name}{counter}" in all_existing_names
                or self._find_filename_collision(f"{base_name}{counter}", all_existing_names) is not None
            ):
                counter += 1
            list_name = f"{base_name}{counter}"
        else:
            list_name = str(list_name).strip()
            if not list_name:
                self.config_error.emit("步骤列表名称不能为空")
                return None

        if list_name in all_existing_names:
            self.config_error.emit(f"步骤列表 '{list_name}' 已存在，无法创建")
            return None

        collision = self._find_filename_collision(list_name, all_existing_names)
        if collision is not None:
            self.config_error.emit(f"步骤列表名称 '{list_name}' 与现有列表 '{collision}' 对应相同文件名，请换一个名称")
            return None

        from datetime import datetime
        now_iso = datetime.now().isoformat()
        step_payload = {
            "steps": [],
            "list_name": list_name,
            "created_time": now_iso,
            "modified_time": now_iso,
        }
        step_lists[list_name] = []
        config["step_lists"] = step_lists
        config["current_step_list"] = list_name

        try:
            save_json_transaction([
                (self.config_file, config),
                (self._get_step_list_config_path(list_name), step_payload),
            ])
            self.config_saved.emit()
            return list_name
        except (OSError, TypeError, ValueError, ConfigTransactionError) as exc:
            self.config_error.emit(f"创建步骤列表失败: {exc}")
            return None
        
    def delete_step_list(self, list_name):
        """删除步骤列表"""
        config = self.load_config()
        step_lists = deepcopy(config.get("step_lists", {}))
        
        if list_name in step_lists:
            original_config = deepcopy(config)
            del step_lists[list_name]
            tx_entries = []
            
            # 如果删除的是当前列表，切换到第一个可用列表
            if config.get("current_step_list") == list_name:
                if step_lists:
                    config["current_step_list"] = list(step_lists.keys())[0]
                else:
                    from datetime import datetime
                    now_iso = datetime.now().isoformat()
                    step_lists["我的步骤1"] = []
                    config["current_step_list"] = "我的步骤1"
                    tx_entries.append((
                        self._get_step_list_config_path("我的步骤1"),
                        {"steps": [], "list_name": "我的步骤1", "created_time": now_iso, "modified_time": now_iso},
                    ))
                    
            config["step_lists"] = step_lists
            tx_entries.insert(0, (self.config_file, config))
            try:
                save_json_transaction(tx_entries)
            except (OSError, TypeError, ValueError, ConfigTransactionError) as exc:
                self.config_error.emit(f"删除步骤列表失败: {exc}")
                return False

            # 若新保留列表复用同一路径（例如删除仅剩的“我的步骤1”并重建），绝不回收该文件
            deleted_path = self._get_step_list_config_path(list_name)
            still_in_use = any(
                self._paths_same_file(deleted_path, self._get_step_list_config_path(remaining))
                for remaining in step_lists
            )
            if still_in_use or self._delete_step_list_config(list_name):
                self.config_saved.emit()
                return True
            self.save_config(original_config)
            return False
            
        return False
        
    def rename_step_list(self, old_name, new_name):
        """重命名步骤列表（防止文件名碰撞，且大小写不敏感同路径改名不回收刚写入的文件）。"""
        new_name = str(new_name).strip() if new_name is not None else ""
        if not new_name or old_name == new_name:
            return False

        config = self.load_config()
        step_lists = deepcopy(config.get("step_lists", {}))
        
        if old_name in step_lists and new_name not in step_lists:
            existing_names = set(step_lists.keys()) | set(self._scan_existing_step_configs())
            collision = self._find_filename_collision(new_name, existing_names, exclude=old_name)
            if collision is not None:
                self.config_error.emit(f"重命名失败：'{new_name}' 与现有列表 '{collision}' 对应相同文件名")
                return False

            from datetime import datetime
            original_config = deepcopy(config)
            old_path = self._get_step_list_config_path(old_name)
            new_path = self._get_step_list_config_path(new_name)
            same_file = self._paths_same_file(old_path, new_path)

            old_step_config = self._load_step_list_config(old_name)
            new_step_config = deepcopy(old_step_config)
            new_step_config["list_name"] = new_name
            new_step_config["modified_time"] = datetime.now().isoformat()
            step_lists[new_name] = deepcopy(step_lists[old_name])
            del step_lists[old_name]
            if config.get("current_step_list") == old_name:
                config["current_step_list"] = new_name
            config["step_lists"] = step_lists
            try:
                save_json_transaction([
                    (self.config_file, config),
                    (new_path, new_step_config),
                ])
                self.config_saved.emit()
            except (OSError, TypeError, ValueError, ConfigTransactionError) as exc:
                self.config_error.emit(f"步骤列表重命名事务失败: {exc}")
                return False
            if same_file or self._delete_step_list_config(old_name):
                return True
            self.save_config(original_config)
            return False
            
        return False
