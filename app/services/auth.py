import hashlib
from datetime import UTC, datetime
from typing import cast

from sqlalchemy.orm import Session, joinedload
from sqlalchemy.sql.elements import ColumnElement

from app.models import APIKey, Organization


def authenticate_api_key(db: Session, raw_key: str):
    key_hash = hashlib.sha256(
        raw_key.encode()
    ).hexdigest()

    now = datetime.now(UTC)

    api_key = (
        db.query(APIKey)
        .options(
            joinedload(APIKey.organization).joinedload(
                Organization.plan
            )
        )
        .filter(
            APIKey.key_hash == key_hash,
            APIKey.is_active.is_(True),
            Organization.is_active.is_(True),
            cast(
                ColumnElement[bool],
                (APIKey.expires_at.is_(None))
                | (APIKey.expires_at > now)
            )
        )
        .join(Organization)
        .first()
    )

    if not api_key:
        return None

    return api_key
