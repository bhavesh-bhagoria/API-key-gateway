
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models import APIKey, Organization


def generate_api_key(db: Session, organization_id: int, label: str):

    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.is_active.is_(True)
    ).first()

    if not organization:
        return None

    # Generate a secure random API key
    raw_key = "gw_" + secrets.token_urlsafe(32)

    # Generate SHA-256 hash
    key_hash = hashlib.sha256(
        raw_key.encode()
    ).hexdigest()

    # Store only the hash
    api_key = APIKey(
        organization_id=organization_id,
        label=label,
        key_prefix=raw_key[:12],
        key_hash=key_hash
    )

    try:
        db.add(api_key)
        db.commit()
        db.refresh(api_key)

        return api_key, raw_key

    except Exception:
        db.rollback()
        raise


def rotate_api_key(db: Session, api_key_id: int):

    # Find the existing API key
    old_api_key = db.query(APIKey).filter(
        APIKey.id == api_key_id
    ).first()

    if not old_api_key:
        return None

    # Check whether the old key is still valid
    now = datetime.now(UTC)

    if (
        not old_api_key.is_active
        or old_api_key.revoked_at is not None
        or (
            old_api_key.expires_at is not None
            and old_api_key.expires_at <= now
        )
    ):
        return None

    # Generate a new secure API key
    raw_key = "gw_" + secrets.token_urlsafe(32)

    key_hash = hashlib.sha256(
        raw_key.encode()
    ).hexdigest()

    # Set old key expiry to 24 hours from now
    old_api_key.expires_at = now + timedelta(hours=24)

    # Create the new API key
    new_api_key = APIKey(
        organization_id=old_api_key.organization_id,
        label=old_api_key.label,
        key_prefix=raw_key[:12],
        key_hash=key_hash
    )

    try:
        db.add(new_api_key)
        db.commit()
        db.refresh(new_api_key)

        return new_api_key, raw_key

    except Exception:
        db.rollback()
        raise


def revoke_api_key(db: Session, api_key_id: int):

    api_key = db.query(APIKey).filter(
        APIKey.id == api_key_id
    ).first()

    if not api_key or not api_key.is_active:
        return None

    setattr(api_key, "is_active", False) # noqa: B010
    setattr(api_key, "revoked_at", datetime.now(UTC)) # noqa: B010

    try:
        db.commit()
        db.refresh(api_key)
        return api_key

    except Exception:
        db.rollback()
        raise
