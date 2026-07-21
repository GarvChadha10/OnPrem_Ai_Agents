"""
AuthManager — Login verification and JWT management.
Uses python-jose for JWT. Password comparison in plain text for Phase 1 dev.
PRODUCTION: Replace password comparison with bcrypt verify.
"""
import os
from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from fastapi import HTTPException, Depends, Header
from services.data.user_resolver import UserResolver

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "CHANGE-THIS-IN-PRODUCTION-use-a-256-bit-random-key")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 24

def login(username: str, password: str) -> dict:
    resolver = UserResolver.instance()
    user = resolver.get_user_by_username(username)
    
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")
        
    # TODO: PRODUCTION: bcrypt.verify(password, user['password'])
    if user["password"] != password:
        raise HTTPException(status_code=401, detail="Invalid username or password")
        
    role_config = resolver.get_role_config(user["role"])
    access_level = role_config.get("access_level", "L1") if role_config else "L1"
    portal_access = role_config.get("portal_access", []) if role_config else []
    
    payload = {
        "sub": user["user_id"],
        "username": user["username"],
        "full_name": user["full_name"],
        "role": user["role"],
        "access_level": access_level,
        "tenant_id": user["tenant_id"],
        "portal_access": portal_access,
        "exp": datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    }
    
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    
    user_profile = {
        "user_id": user["user_id"],
        "full_name": user["full_name"],
        "role": user["role"],
        "access_level": access_level,
        "portal_access": portal_access,
        "leave_balance": user["leave_balance"],
        "manager_id": user.get("manager_id"),
        "tenant_id": user["tenant_id"]
    }
    
    return {"token": token, "user_profile": user_profile}

def verify_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Token expired or invalid")

from fastapi import HTTPException, Depends, Header, Query

def get_current_user(authorization: str = Header(None), token: str = Query(None)) -> dict:
    if token:
        return verify_token(token)
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    auth_token = authorization.split(" ")[1]
    return verify_token(auth_token)
