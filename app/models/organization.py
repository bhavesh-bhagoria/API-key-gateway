from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.database import Base


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), unique=True, nullable=False)

    plan_id = Column(
        Integer,
        ForeignKey("subscription_plans.id"),
        nullable=False
    )

    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    billing_period_start = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    monthly_used_requests = Column(
        Integer,
        nullable=False,
        default=0,
        server_default="0"
    )
    plan = relationship("SubscriptionPlan")
    api_keys = relationship("APIKey", back_populates="organization")