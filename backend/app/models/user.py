from sqlalchemy import Column, Integer, String, DateTime, func

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    # Comma-separated role names, e.g. "CREATOR" or "CREATOR,APPROVER"
    roles = Column(String(128), nullable=False, default="CREATOR")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def role_list(self) -> list[str]:
        return [r.strip() for r in (self.roles or "").split(",") if r.strip()]

    def has_role(self, role: str) -> bool:
        return role in self.role_list()

    def is_approver(self) -> bool:
        return self.has_role("APPROVER")

    def is_creator(self) -> bool:
        return self.has_role("CREATOR")
