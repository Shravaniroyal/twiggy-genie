from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from .models import User
from .services import user_from_token


def current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Missing bearer token", headers={"WWW-Authenticate": "Bearer"})
    u = user_from_token(db, authorization[7:].strip())
    if not u:
        raise HTTPException(401, "Invalid token", headers={"WWW-Authenticate": "Bearer"})
    return u
