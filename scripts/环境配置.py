#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
环境配置读取模块
"""

import os
import sys
import configparser

def get_conda_env_from_config():
    """从配置文件读取conda环境路径"""
    try:
        # 获取配置文件路径
        current_dir = os.path.dirname(os.path.abspath(__file__))
        config_file = os.path.join(current_dir, "环境配置.ini")
        
        if not os.path.exists(config_file):
            print(f"⚠️  配置文件不存在: {config_file}")
            return None
        
        # 读取配置文件
        config = configparser.ConfigParser()
        config.read(config_file, encoding='utf-8')
        
        # 获取conda环境路径
        if 'CONDA_ENVIRONMENT' in config and 'CONDA_ENV_PATH' in config['CONDA_ENVIRONMENT']:
            conda_path = config['CONDA_ENVIRONMENT']['CONDA_ENV_PATH'].strip()
            if conda_path:
                return conda_path
        
        return None
        
    except Exception as e:
        print(f"❌ 读取配置文件失败: {e}")
        return None

def get_conda_python_exe():
    """获取配置的虚拟环境 Python；未配置或路径不存在时平滑回退当前解释器。"""
    conda_env_path = get_conda_env_from_config() or os.environ.get("CONDA_PREFIX")
    if not conda_env_path:
        return sys.executable
    
    python_exe = os.path.join(conda_env_path, "python.exe")
    if os.path.exists(python_exe):
        print(f"🐍 使用虚拟环境: {conda_env_path}")
        return python_exe
    print(f"⚠️  配置的虚拟环境不存在: {conda_env_path}")
    print("💡 请检查 scripts/环境配置.ini 中的 CONDA_ENV_PATH，将回退到当前 Python")
    return sys.executable

def validate_conda_environment():
    """验证conda环境是否可用"""
    python_exe = get_conda_python_exe()
    
    if python_exe == sys.executable:
        print("ℹ️  使用系统默认Python环境")
        return True
    
    try:
        # 尝试运行Python版本检查
        import subprocess
        result = subprocess.run([python_exe, "--version"], 
                              capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            version = result.stdout.strip()
            print(f"✅ conda环境验证成功: {version}")
            return True
        else:
            print(f"❌ conda环境验证失败: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        print("❌ conda环境验证超时")
        return False
    except Exception as e:
        print(f"❌ conda环境验证异常: {e}")
        return False

if __name__ == "__main__":
    print("="*60)
    print("🔧 conda环境配置验证工具")
    print("="*60)
    
    print("📋 当前配置:")
    conda_path = get_conda_env_from_config()
    if conda_path:
        print(f"   配置文件路径: {conda_path}")
    else:
        print("   配置文件路径: 未配置，使用默认路径")
    
    print(f"   Python可执行文件: {get_conda_python_exe()}")
    
    print("\n🧪 验证环境:")
    if validate_conda_environment():
        print("🎉 环境配置正确，可以正常使用！")
    else:
        print("⚠️  环境配置有问题，请检查设置")
        print("💡 解决方案:")
        print("   1. 检查环境配置.ini文件中的路径")
        print("   2. 确保conda环境已正确安装")
        print("   3. 验证Python可执行文件是否存在")
    
    print("="*60)
    input("按回车键退出...")
