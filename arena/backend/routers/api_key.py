import secrets
import hashlib

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from auth import get_current_user
from app.models.api_key import APIKey


router = APIRouter()


@router.post("/")
def generate_api_key(
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
   
    prefix = secrets.token_hex(8)
    secret = secrets.token_urlsafe(32)

    # Construct the complete API key
    api_key = f"rd_live_{prefix}.{secret}"

    # Hash the complete key before storing it
    key_hash = hashlib.sha256(
        api_key.encode()
    ).hexdigest()

    new_key = APIKey(
        user_id=current_user,
        key_prefix=prefix,
        key_hash=key_hash
    )

    db.add(new_key)
    db.commit()

    # Return the original key only once
    return {
        "message": "API key generated successfully",
        "api_key": api_key
    }