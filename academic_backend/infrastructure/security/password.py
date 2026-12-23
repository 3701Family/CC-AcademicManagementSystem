"""口令哈希（scrypt，独立随机盐，参数随哈希保存）。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

_ALGORITHM = "scrypt"
_N = 2**15
_R = 8
_P = 1
_DKLEN = 32
_SALT_BYTES = 16
_MAXMEM = 64 * 1024 * 1024


class PasswordHasher:
    """不可逆口令哈希；不保存、不返回明文。"""

    _dummy_hash: str | None = None

    def hash(self, password: str) -> str:
        if not isinstance(password, str) or not password:
            raise ValueError("password must be a non-empty string")
        salt = secrets.token_bytes(_SALT_BYTES)
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=_N,
            r=_R,
            p=_P,
            dklen=_DKLEN,
            maxmem=_MAXMEM,
        )
        return "{}${}${}${}${}${}".format(
            _ALGORITHM,
            _N,
            _R,
            _P,
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(digest).decode("ascii"),
        )

    def verify(self, password: str, encoded: str) -> bool:
        if not isinstance(password, str) or not isinstance(encoded, str):
            return False
        parts = encoded.split("$")
        if len(parts) != 6 or parts[0] != _ALGORITHM:
            return False
        try:
            n = int(parts[1])
            r = int(parts[2])
            p = int(parts[3])
            salt = base64.b64decode(parts[4], validate=True)
            expected = base64.b64decode(parts[5], validate=True)
        except (ValueError, TypeError):
            return False
        if n < 2**14 or n > 2**20 or r < 1 or p < 1:
            return False
        try:
            actual = hashlib.scrypt(
                password.encode("utf-8"),
                salt=salt,
                n=n,
                r=r,
                p=p,
                dklen=len(expected),
                maxmem=_MAXMEM,
            )
        except ValueError:
            return False
        return hmac.compare_digest(actual, expected)

    def verify_dummy(self, password: str) -> None:
        """用户不存在时执行等价哈希校验，降低用户名枚举的时序差异。"""

        if PasswordHasher._dummy_hash is None:
            PasswordHasher._dummy_hash = self.hash("dummy-password-1")
        self.verify(password, PasswordHasher._dummy_hash)
