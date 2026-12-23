"""内存登录会话存储。"""

from __future__ import annotations

import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from academic_backend.interfaces.errors import AuthenticationError


@dataclass(frozen=True)
class AuthSession:
    token: str
    account_id: int
    username: str
    roles: tuple[str, ...]
    created_at: datetime
    expires_at: datetime


class AuthSessionStore:
    """登录会话仅存在于进程内存，服务重启后全部失效。"""

    def __init__(self, ttl_seconds: int) -> None:
        self._ttl = timedelta(seconds=ttl_seconds)
        self._sessions: dict[str, AuthSession] = {}
        self._lock = threading.RLock()

    def create(
        self, account_id: int, username: str, roles: tuple[str, ...] = ()
    ) -> AuthSession:
        now = datetime.now(timezone.utc)
        session = AuthSession(
            token=f"ab_{secrets.token_urlsafe(48)}",
            account_id=account_id,
            username=username,
            roles=tuple(roles),
            created_at=now,
            expires_at=now + self._ttl,
        )
        with self._lock:
            self._sessions[session.token] = session
        return session

    def get(self, token: str) -> AuthSession:
        with self._lock:
            session = self._sessions.get(token)
            if session is None:
                raise AuthenticationError("登录会话无效或已过期")
            if session.expires_at <= datetime.now(timezone.utc):
                self._sessions.pop(token, None)
                raise AuthenticationError("登录会话无效或已过期")
            return session

    def revoke(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token, None)

    def revoke_account(self, account_id: int) -> None:
        with self._lock:
            tokens = [
                token
                for token, session in self._sessions.items()
                if session.account_id == account_id
            ]
            for token in tokens:
                self._sessions.pop(token, None)

    def purge_expired(self) -> int:
        now = datetime.now(timezone.utc)
        with self._lock:
            expired = [
                token for token, session in self._sessions.items() if session.expires_at <= now
            ]
            for token in expired:
                self._sessions.pop(token, None)
            return len(expired)

    def count(self) -> int:
        with self._lock:
            return len(self._sessions)
