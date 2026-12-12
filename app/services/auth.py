import hashlib

from sqlalchemy.orm import Session
from app.models import APIKey, Organization


def authenticate_api_key(db: Session, raw_key: str):

    # Convert the received API key into SHA-256 hash
    key_hash = hashlib.sha256(
        raw_key.encode()
    ).hexdigest()

    # Find the matching active API key
    api_key = db.query(APIKey).join(
        Organization
    ).filter(
        APIKey.key_hash == key_hash,
        APIKey.is_active.is_(True),
        Organization.is_active.is_(True)
    ).first()

    if not api_key:
        return None

    return api_key