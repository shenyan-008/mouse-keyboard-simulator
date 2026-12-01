# 贡献指南 (Contributing)

感谢你对本项目的关注与支持！在提交 Issue 或 Pull Request 之前，请先阅读以下说明。

## 开发环境配置

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
```

## 运行测试

所有自动化测试必须在**离屏且配置隔离**的模式下通过，严禁让测试污染用户正式配置或向真实桌面发送鼠标/键盘事件：

```bash
set PYTHONDONTWRITEBYTECODE=1
set QT_QPA_PLATFORM=offscreen
python -X utf8 -m pytest
```

## 代码规范

- 核心执行与配置逻辑放在 `core/`，界面逻辑放在 `gui/`，保持模块边界清晰。
- 涉及按键/鼠标按下的路径必须使用 `try ... finally` 确保异常或取消时安全释放，防止系统卡键。
- 涉及配置文件写入的路径必须走 `core/config_transaction.py` 原子替换与备份流程。
- 新增或修复功能请补充对应的隔离自动化测试用例，并确保 `pytest` 单进程全量通过。
- 请勿在提交中包含个人 `config.json`、`configs/`、`data/`、本机绝对路径或临时构建产物。

## 提交信息建议

推荐使用清晰的约定式提交前缀：

- `fix(...)`: 缺陷修复
- `feat(...)`: 新功能
- `test(...)`: 补充或改进测试
- `docs(...)`: 文档更新
- `chore(...)`: 构建、CI 与工程维护
