"""键盘和文本递增逻辑"""

from core.text_increment_engine import text_increment_engine


class IncrementMixin:
    """键盘按键递增和文本递增的计算逻辑。

    作为 mixin 使用，通过 self 访问 AutomationEngine 的属性和信号。
    """

    def _apply_keyboard_increment(self, keys, increment_config, loop_iteration):
        """应用键盘步进增量"""
        if loop_iteration == 0:
            return keys

        keyboard_config = increment_config.get("keyboard", {})
        modified_keys = keys.copy()

        for i, key in enumerate(keys):
            key_config = keyboard_config.get(f"key_{i}", {})
            if key_config.get("enabled", False):
                modified_keys[i] = self._increment_key_value(key, key_config, loop_iteration)

        return modified_keys

    def _calculate_key_repeat_counts(self, keys, increment_config, loop_iteration):
        """计算每个按键的重复次数"""
        repeat_counts = []
        keyboard_config = increment_config.get("keyboard", {})

        for i, key in enumerate(keys):
            key_config = keyboard_config.get(f"key_{i}", {})
            if key_config.get("repeat_enabled", False):
                repeat_step = key_config.get("repeat_step", 1)
                repeat_count = 1 + (loop_iteration * repeat_step)
                repeat_counts.append(repeat_count)
                print(f"按键 '{key}' 在第{loop_iteration+1}次循环中重复 {repeat_count} 次")
            else:
                repeat_counts.append(1)

        return repeat_counts

    def _expand_keys_with_repeats(self, keys, increment_config, loop_iteration):
        """根据重复配置扩展按键列表，将重复的按键添加到组合键中"""
        keyboard_config = increment_config.get("keyboard", {})
        expanded_keys = []
        expanded_hold_states = []

        for i, key in enumerate(keys):
            key_config = keyboard_config.get(f"key_{i}", {})
            final_key = key
            if key_config.get("enabled", False):
                final_key = self._increment_key_value(key, key_config, loop_iteration)

            hold_enabled = key_config.get("hold_enabled", True)

            if key_config.get("repeat_enabled", False):
                repeat_step = key_config.get("repeat_step", 1)
                repeat_count = 1 + (loop_iteration * repeat_step)
                print(f"按键 '{key}' -> '{final_key}' 在组合键中重复 {repeat_count} 次，长按状态: {hold_enabled}")

                for _ in range(repeat_count):
                    expanded_keys.append(final_key)
                    expanded_hold_states.append(hold_enabled)
            else:
                expanded_keys.append(final_key)
                expanded_hold_states.append(hold_enabled)

        return expanded_keys, expanded_hold_states

    def _apply_text_increment(self, text, increment_config, loop_iteration):
        """应用文本步进增量（使用智能文本增量引擎）"""
        if loop_iteration == 0:
            return text

        text_config = increment_config.get("text", {})
        if not text_config.get("enabled", False):
            return text

        step_value = text_config.get("step", 1)
        range_config = {
            "min": text_config.get("range_min", 0),
            "max": text_config.get("range_max", 999)
        }

        try:
            return text_increment_engine.increment_text(
                text=text,
                step=step_value,
                loop_iteration=loop_iteration,
                range_config=range_config
            )
        except Exception as e:
            print(f"文本增量处理错误: {e}")
            return text

    def _generate_random_text(self, step, loop_iteration):
        """生成随机文本"""
        try:
            from core.random_text_engine import random_text_engine, RandomTextType

            random_config = step.get("random_config", {})
            if not random_config:
                print("⚠️  随机文本配置为空，使用默认配置")
                return "随机文本"

            text_type = random_config.get("text_type", RandomTextType.MIXED)
            if isinstance(text_type, str):
                try:
                    text_type = RandomTextType(text_type)
                except ValueError:
                    text_type = RandomTextType.MIXED

            length = random_config.get("length", 10)
            random_text = random_text_engine.generate_random_text(text_type, length, random_config)
            return random_text

        except Exception as e:
            print(f"随机文本生成错误: {e}")
            return f"随机文本_{loop_iteration}"

    def _increment_key_value(self, key, key_config, loop_iteration):
        """递增按键值"""
        increment_type = key_config.get("type", "number")
        step_value = key_config.get("step", 1)
        range_min = key_config.get("range_min", 0)
        range_max = key_config.get("range_max", 9)
        case_type = key_config.get("case", "upper")

        if increment_type == "number":
            try:
                current_num = int(key)
                new_num = current_num + (step_value * loop_iteration)

                if new_num > range_max:
                    range_size = range_max - range_min + 1
                    new_num = range_min + ((new_num - range_min) % range_size)
                elif new_num < range_min:
                    range_size = range_max - range_min + 1
                    new_num = range_max - ((range_min - new_num - 1) % range_size)

                return str(new_num)
            except ValueError:
                return key

        elif increment_type == "letter":
            if len(key) == 1 and key.isalpha():
                if case_type == "lower":
                    base_key = key.lower()
                    current_ord = ord(base_key)
                    new_ord = current_ord + (step_value * loop_iteration)

                    actual_min = max(97, range_min)
                    actual_max = min(122, range_max)

                    if new_ord > actual_max:
                        range_size = actual_max - actual_min + 1
                        new_ord = actual_min + ((new_ord - actual_min) % range_size)
                    elif new_ord < actual_min:
                        range_size = actual_max - actual_min + 1
                        new_ord = actual_max - ((actual_min - new_ord - 1) % range_size)

                    return chr(new_ord)
                else:
                    base_key = key.upper()
                    current_ord = ord(base_key)
                    new_ord = current_ord + (step_value * loop_iteration)

                    actual_min = max(65, range_min)
                    actual_max = min(90, range_max)

                    if new_ord > actual_max:
                        range_size = actual_max - actual_min + 1
                        new_ord = actual_min + ((new_ord - actual_min) % range_size)
                    elif new_ord < actual_min:
                        range_size = actual_max - actual_min + 1
                        new_ord = actual_max - ((actual_min - new_ord - 1) % range_size)

                    return chr(new_ord)
            return key

        elif increment_type == "function_key":
            if key.startswith('F') or key.startswith('f'):
                try:
                    current_num = int(key[1:])
                    new_num = current_num + (step_value * loop_iteration)

                    f_min = max(1, range_min)
                    f_max = min(12, range_max)

                    if new_num > f_max:
                        new_num = f_min + ((new_num - f_min) % (f_max - f_min + 1))
                    elif new_num < f_min:
                        new_num = f_max - ((f_min - new_num - 1) % (f_max - f_min + 1))

                    return f"F{new_num}" if key[0].isupper() else f"f{new_num}"
                except ValueError:
                    return key
            return key

        return key
