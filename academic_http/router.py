"""把公开 Facade 方法路由为 HTTP 调用。

路由约定为 ``POST /api/{facade}/{method}``。路由层只依赖 Facade 的公开方法签名
和接口层 DTO，不访问应用服务内部，也不直接操作数据库。
"""

from __future__ import annotations

import inspect
import typing

from academic_backend.interfaces.errors import (
    AuthenticationError,
    NotFoundError,
    ValidationError,
)

from academic_http.codec import decode_value, describe_type, is_dataclass_type

FACADE_NAMES: tuple[str, ...] = (
    "auth",
    "student",
    "teacher",
    "admin",
    "counselor",
    "reporting",
    "system",
)


class FacadeRouter:
    def __init__(self, backend: object) -> None:
        self._backend = backend
        self._facades = {
            name: getattr(backend, name)
            for name in FACADE_NAMES
            if getattr(backend, name, None) is not None
        }

    def facade_names(self) -> tuple[str, ...]:
        return tuple(self._facades)

    def resolve(self, facade_name: str, method_name: str):
        facade = self._facades.get(facade_name)
        if facade is None:
            raise NotFoundError("路由不存在")
        if method_name.startswith("_"):
            raise NotFoundError("路由不存在")
        method = getattr(facade, method_name, None)
        if method is None or not callable(method):
            raise NotFoundError("路由不存在")
        return method

    @staticmethod
    def _hints(method) -> dict[str, typing.Any]:
        function = getattr(method, "__func__", method)
        return typing.get_type_hints(function)

    @staticmethod
    def _signature(method) -> inspect.Signature:
        return inspect.signature(method)

    @staticmethod
    def _has_token(signature: inspect.Signature) -> bool:
        return "token" in signature.parameters

    @staticmethod
    def _type_for(hints: dict[str, typing.Any], name: str) -> typing.Any:
        if name not in hints:
            raise ValidationError(f"参数 {name} 缺少类型注解")
        return hints[name]

    def call(
        self,
        facade_name: str,
        method_name: str,
        body: dict[str, typing.Any],
        token: str | None,
    ) -> typing.Any:
        method = self.resolve(facade_name, method_name)
        signature = self._signature(method)
        hints = self._hints(method)
        has_token = self._has_token(signature)
        if has_token and not token:
            raise AuthenticationError("缺少 Authorization: Bearer 会话令牌")

        params = [
            parameter
            for parameter in signature.parameters.values()
            if parameter.name != "token"
        ]
        if any(
            parameter.kind
            in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
            for parameter in params
        ):
            raise ValidationError("该 Facade 方法暂不支持可变参数")

        if not isinstance(body, dict):
            raise ValidationError("请求体必须是 JSON 对象")

        if not params:
            if body:
                raise ValidationError("该接口不接受请求体")
            kwargs: dict[str, typing.Any] = {}
        elif (
            len(params) == 1
            and is_dataclass_type(
                self._type_for(hints, params[0].name)
            )
            and params[0].name not in body
        ):
            parameter = params[0]
            kwargs = {
                parameter.name: decode_value(
                    body,
                    self._type_for(hints, parameter.name),
                    parameter.name,
                )
            }
        else:
            names = {parameter.name for parameter in params}
            unknown = sorted(set(body) - names)
            if unknown:
                raise ValidationError(f"请求体包含未知参数: {', '.join(unknown)}")
            kwargs = {}
            for parameter in params:
                if parameter.name not in body:
                    if parameter.default is inspect.Parameter.empty:
                        raise ValidationError(f"缺少参数: {parameter.name}")
                    continue
                kwargs[parameter.name] = decode_value(
                    body[parameter.name],
                    self._type_for(hints, parameter.name),
                    parameter.name,
                )

        if has_token:
            kwargs["token"] = token
        return method(**kwargs)

    def catalog(self) -> dict[str, typing.Any]:
        facades: dict[str, typing.Any] = {}
        for facade_name, facade in self._facades.items():
            methods: dict[str, typing.Any] = {}
            for method_name in dir(facade):
                if method_name.startswith("_"):
                    continue
                method = getattr(facade, method_name)
                if not callable(method):
                    continue
                signature = self._signature(method)
                if any(
                    parameter.kind
                    in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
                    for parameter in signature.parameters.values()
                ):
                    continue
                try:
                    hints = self._hints(method)
                except Exception:
                    hints = {}
                parameters = []
                for parameter in signature.parameters.values():
                    if parameter.name == "token":
                        continue
                    parameters.append(
                        {
                            "name": parameter.name,
                            "type": describe_type(hints.get(parameter.name)),
                            "required": parameter.default is inspect.Parameter.empty,
                        }
                    )
                methods[method_name] = {
                    "token_required": self._has_token(signature),
                    "params": parameters,
                }
            facades[facade_name] = methods
        return {"facades": facades}
