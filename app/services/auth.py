
import hashlib
from datetime import datetime, timezone

from sqlalchemy.orm import Session
from app.models import APIKey, Organization


def authenticate_api_key(db: Session, raw_key: str):

    # Convert the received API key into SHA-256 hash
    key_hash = hashlib.sha256(
        raw_key.encode()
    ).hexdigest()

    # Get the current UTC time
    now = datetime.now(timezone.utc)

    # Find a valid API key
    api_key = db.query(APIKey).join(
        Organization
    ).filter(
        APIKey.key_hash == key_hash,
        APIKey.is_active.is_(True),
        Organization.is_active.is_(True),
        (APIKey.expires_at.is_(None)) | (APIKey.expires_at > now)
    ).first()

    if not api_key:
        return None

    return api_key
