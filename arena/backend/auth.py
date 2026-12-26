import os
from pathlib import Path
from clerk_backend_api import Clerk
from clerk_backend_api.security.types import AuthenticateRequestOptions
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer
import hashlib
import hmac
from sqlalchemy.orm import Session
from database import get_db
from app.models.api_key import APIKey

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env.local")

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials=Depends(bearer_scheme)
) -> str:

    if credentials is None:
        raise HTTPException(status_code=401, detail="Unauthorized")

    secret_key = os.getenv("CLERK_SECRET_KEY")

    if not secret_key:
        raise RuntimeError("CLERK_SECRET_KEY is not configured")

    authorized_parties = [
        party.strip()
        for party in os.getenv("CLERK_AUTHORIZED_PARTIES", "").split(",")
        if party.strip()
    ]

    if not authorized_parties:
        raise RuntimeError("CLERK_AUTHORIZED_PARTIES is not configured")

    with Clerk(bearer_auth=secret_key) as clerk:
        request_state = clerk.authenticate_request(
            request,
            AuthenticateRequestOptions(
                authorized_parties=authorized_parties,
                accepts_token=["session_token"],
            ),
        )

    if not request_state.is_signed_in:
        raise HTTPException(status_code=401, detail="Unauthorized")

    payload = request_state.payload
    user_id = payload.get("sub") if payload else None

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Authenticated token missing subject",
        )

    return user_id

def get_current_user_api(
    credentials=Depends(bearer_scheme),
    db: Session = Depends(get_db)
) -> str:

    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing API key")

    api_key = credentials.credentials

    # Check the key's format
    key_prefix_marker = "rd_live_"

    if not api_key.startswith(key_prefix_marker):
        raise HTTPException(status_code=401, detail="Invalid API key")

    key_parts = api_key[len(key_prefix_marker):].split(".", 1)

    if len(key_parts) != 2 or not all(key_parts):
        raise HTTPException(status_code=401, detail="Invalid API key")

    prefix = key_parts[0]

    # Find the key using its public prefix
    stored_key = (
        db.query(APIKey)
        .filter(
            APIKey.key_prefix == prefix,
            APIKey.revoked_at.is_(None)
        )
        .first()
    )

    if stored_key is None:
        raise HTTPException(status_code=401, detail="Invalid API key")

    # Hash the supplied key and compare it with the stored hash
    supplied_hash = hashlib.sha256(api_key.encode()).hexdigest()

    if not hmac.compare_digest(supplied_hash, stored_key.key_hash):
        raise HTTPException(status_code=401, detail="Invalid API key")

    return stored_key.user_id

##  Review ##
def get_user_any(
    request: Request,
    credentials=Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> str:
    if credentials and credentials.credentials.startswith("rd_live_"):
        return get_current_user_api(credentials, db)
    return get_current_user(request, credentials)