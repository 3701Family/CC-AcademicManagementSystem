"""HTTP JSON 请求到 Python DTO 的类型化解码。

只依赖 ``academic_backend.interfaces.dto`` 中 DTO 的 dataclass 形状和类型注解，
不依赖任何应用服务或 Repository。
"""

from __future__ import annotations

import base64
import binascii
import dataclasses
import types
import typing
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from enum import Enum
from pathlib import Path
from typing import Any, get_args, get_origin, get_type_hints

from academic_backend.interfaces.errors import ValidationError

_UNION_ORIGINS = (typing.Union, types.UnionType)


def is_dataclass_type(annotation: Any) -> bool:
    return isinstance(annotation, type) and dataclasses.is_dataclass(annotation)


def _decode_union(value: Any, args: tuple[Any, ...], path: str) -> Any:
    if value is None and type(None) in args:
        return None
    candidates = [arg for arg in args if arg is not type(None)]
    if len(candidates) != 1:
        raise ValidationError(f"{path} 的联合类型暂不支持")
    return decode_value(value, candidates[0], path)


def _decode_sequence(value: Any, origin: Any, args: tuple[Any, ...], path: str) -> Any:
    if not isinstance(value, (list, tuple)):
        raise ValidationError(f"{path} 必须是数组")
    if origin is tuple:
        if len(args) == 2 and args[1] is Ellipsis:
            return tuple(decode_value(item, args[0], f"{path}[{index}]") for index, item in enumerate(value))
        if len(args) != len(value):
            raise ValidationError(f"{path} 的元组长度不符")
        return tuple(
            decode_value(item, item_type, f"{path}[{index}]")
            for index, (item, item_type) in enumerate(zip(value, args))
        )
    element_type = args[0] if args else Any
    decoded = [decode_value(item, element_type, f"{path}[{index}]") for index, item in enumerate(value)]
    if origin is list:
        return decoded
    if origin is set:
        return set(decoded)
    if origin is frozenset:
        return frozenset(decoded)
    raise ValidationError(f"{path} 的集合类型暂不支持")


def _decode_mapping(value: Any, args: tuple[Any, ...], path: str) -> Any:
    if not isinstance(value, dict):
        raise ValidationError(f"{path} 必须是对象")
    key_type, value_type = args if len(args) == 2 else (Any, Any)
    decoded: dict[Any, Any] = {}
    for key, item in value.items():
        decoded_key = decode_value(key, key_type, f"{path} 的键")
        decoded[decoded_key] = decode_value(item, value_type, f"{path}.{key}")
    return decoded


def decode_dataclass(annotation: type, value: Any, path: str) -> Any:
    if not isinstance(value, dict):
        raise ValidationError(f"{path} 必须是 JSON 对象")
    type_hints = get_type_hints(annotation)
    fields = {field.name: field for field in dataclasses.fields(annotation)}
    unknown = sorted(set(value) - set(fields))
    if unknown:
        raise ValidationError(f"{path} 包含未知字段: {', '.join(unknown)}")
    kwargs: dict[str, Any] = {}
    for name, item in value.items():
        field = fields[name]
        if not field.init:
            raise ValidationError(f"{path}.{name} 不可由请求设置")
        hint = type_hints.get(name, Any)
        kwargs[name] = decode_value(item, hint, f"{path}.{name}")
    try:
        return annotation(**kwargs)
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{path} 构造失败: {error}") from None


def decode_value(value: Any, annotation: Any, path: str = "value") -> Any:
    """按类型注解把 JSON 值解码为 Python 值。"""

    if annotation is Any or annotation is typing.Any:
        return value
    origin = get_origin(annotation)
    args = get_args(annotation)

    if origin in _UNION_ORIGINS:
        return _decode_union(value, args, path)
    if origin is typing.Literal:
        if value not in args:
            raise ValidationError(f"{path} 不在允许的取值集合内")
        return value
    if origin in (list, tuple, set, frozenset):
        return _decode_sequence(value, origin, args, path)
    if origin is dict:
        return _decode_mapping(value, args, path)
    if is_dataclass_type(annotation):
        return decode_dataclass(annotation, value, path)

    if annotation is bool:
        if not isinstance(value, bool):
            raise ValidationError(f"{path} 必须是布尔值")
        return value
    if annotation is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError(f"{path} 必须是整数")
        return value
    if annotation is bytes:
        # 直接调用 router 时允许已经解码的 bytes；JSON 传输使用标准 base64。
        if isinstance(value, bytes):
            return value
        if not isinstance(value, str):
            raise ValidationError(f"{path} 必须是 base64 字符串")
        try:
            return base64.b64decode(value.encode("ascii"), validate=True)
        except (binascii.Error, ValueError, UnicodeEncodeError):
            raise ValidationError(f"{path} 必须是合法的 base64 字符串") from None
    if annotation is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationError(f"{path} 必须是数字")
        return float(value)
    if annotation is str:
        if not isinstance(value, str):
            raise ValidationError(f"{path} 必须是字符串")
        return value
    if annotation is Decimal:
        if isinstance(value, bool) or not isinstance(value, (str, int, float)):
            raise ValidationError(f"{path} 必须是十进制数")
        try:
            parsed = Decimal(str(value))
        except InvalidOperation:
            raise ValidationError(f"{path} 必须是十进制数") from None
        if not parsed.is_finite():
            raise ValidationError(f"{path} 必须是有限十进制数")
        return parsed
    if annotation is datetime:
        if not isinstance(value, str):
            raise ValidationError(f"{path} 必须是 ISO 时间字符串")
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            raise ValidationError(f"{path} 必须是 ISO 时间字符串") from None
    if annotation is date:
        if not isinstance(value, str):
            raise ValidationError(f"{path} 必须是 YYYY-MM-DD 日期字符串")
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise ValidationError(f"{path} 必须是 YYYY-MM-DD 日期字符串") from None
    if annotation is time:
        if not isinstance(value, str):
            raise ValidationError(f"{path} 必须是 HH:MM:SS 时间字符串")
        try:
            return time.fromisoformat(value)
        except ValueError:
            raise ValidationError(f"{path} 必须是 HH:MM:SS 时间字符串") from None
    if annotation is Path:
        if not isinstance(value, str):
            raise ValidationError(f"{path} 必须是路径字符串")
        return Path(value)
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        try:
            return annotation(value)
        except ValueError:
            raise ValidationError(f"{path} 不是合法的 {annotation.__name__} 取值") from None
    if annotation is type(None):
        if value is None:
            return None
        raise ValidationError(f"{path} 必须为 null")
    raise ValidationError(f"{path} 的类型暂不支持")


def describe_type(annotation: Any) -> str:
    if annotation is None or annotation is Any or annotation is typing.Any:
        return "any"
    if annotation is type(None):
        return "null"
    if is_dataclass_type(annotation):
        return annotation.__name__
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin in _UNION_ORIGINS:
        return " | ".join(describe_type(arg) for arg in args)
    if origin in (list, tuple, set, frozenset, dict):
        name = getattr(origin, "__name__", str(origin))
        if not args:
            return name
        return f"{name}[{', '.join(describe_type(arg) for arg in args)}]"
    if hasattr(annotation, "__name__"):
        return annotation.__name__
    return str(annotation).replace("typing.", "")
