"""事务边界。"""

from academic_backend.infrastructure.unit_of_work.uow import UnitOfWork, UnitOfWorkFactory

__all__ = ["UnitOfWork", "UnitOfWorkFactory"]
