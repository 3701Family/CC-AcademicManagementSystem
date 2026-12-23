"""接口门面。"""

from academic_backend.interfaces.facade.admin import AdminFacade
from academic_backend.interfaces.facade.auth import AuthFacade

__all__ = ["AdminFacade", "AuthFacade"]
