import questionary
from pydantic import BaseModel
from typing import Any, Type, get_origin, get_args
import inspect


def _is_secret_field(field_name: str) -> bool:
    """判断字段是否为敏感字段（如密码、密钥）"""
    secret_keywords = ["password", "secret", "key", "token", "api_key"]
    return any(kw in field_name.lower() for kw in secret_keywords)


def _prompt_for_field(field_name: str, field_info, current_value: Any = None) -> Any:
    """
    根据字段类型生成 questionary 提示，并返回用户输入的值
    """
    field_type = field_info.annotation
    description = field_info.description or field_name.replace(
        "_", " ").title()
    default = current_value if current_value is not None else field_info.default

    # 处理 Optional 类型（例如 Optional[str]）
    origin = get_origin(field_type)
    if origin is not None and origin is type(None) or origin is list:
        # 可选类型：取第一个非 None 的参数
        args = get_args(field_type)
        non_none_args = [arg for arg in args if arg is not type(None)]
        if non_none_args:
            field_type = non_none_args[0]
            # 如果默认值是 None，我们可能需要特殊处理，但这里先按普通类型处理

    # 根据类型选择 questionary 组件
    if field_type == str:
        if _is_secret_field(field_name):
            return questionary.password(
                f"{description}:",
                default=default if default != ... else ""
            ).ask()
        else:
            return questionary.text(
                f"{description}:",
                default=default if default != ... else ""
            ).ask()
    elif field_type == int:
        # 注意：questionary.text 返回字符串，需要转换
        value = questionary.text(
            f"{description}:",
            default=str(default) if default != ... else ""
        ).ask()
        try:
            return int(value)
        except ValueError:
            print("无效的整数，将使用默认值")
            return default if default != ... else 0
    elif field_type == bool:
        return questionary.confirm(
            f"{description}?",
            default=default if default != ... else False
        ).ask()
    elif field_type == float:
        value = questionary.text(
            f"{description}:",
            default=str(default) if default != ... else ""
        ).ask()
        try:
            return float(value)
        except ValueError:
            print("无效的浮点数，将使用默认值")
            return default if default != ... else 0.0
    elif isinstance(field_type, type) and issubclass(field_type, BaseModel):
        # 嵌套模型：递归处理
        return interactive_config(field_type, current_value or {})
    else:
        # 其他类型（如列表、枚举等）暂不处理，直接使用默认值或跳过
        print(f"跳过字段 {field_name}（不支持的类型 {field_type}）")
        return default if default != ... else None


def interactive_config(model_class: Type[BaseModel], current_data: dict = None) -> dict:
    """
    根据 pydantic 模型，交互式地询问用户所有字段，返回配置字典
    """
    current_data = current_data or {}
    result = {}
    for field_name, field_info in model_class.model_fields.items():
        current_value = current_data.get(field_name)
        result[field_name] = _prompt_for_field(
            field_name, field_info, current_value)
    return result
