import secrets
import hashlib

from sqlalchemy.orm import Session
from app.models import APIKey, Organization


def generate_api_key(db: Session, organization_id: int, label: str):

    organization = db.query(Organization).filter(
        Organization.id == organization_id,
        Organization.is_active == True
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