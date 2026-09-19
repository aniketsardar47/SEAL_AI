from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from bson import ObjectId
from fastapi import HTTPException, status
from passlib.context import CryptContext
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.errors import PyMongoError


# ============================================================
# Configuration
# ============================================================

MONGO_URI = os.getenv("SEAL_MONGODB_URI", "mongodb://localhost:27017")
MONGO_DB_NAME = os.getenv("SEAL_MONGODB_DB", "seal_ai")
MONGO_USERS_COLLECTION = os.getenv(
    "SEAL_MONGODB_USERS_COLLECTION",
    "SEAL_AUTH",
)

JWT_SECRET_KEY = os.getenv(
    "SEAL_JWT_SECRET_KEY",
    "seal-dev-secret-key-change-in-production",
)
JWT_ALGORITHM = os.getenv("SEAL_JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("SEAL_JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60")
)

DEFAULT_USERS = [
    {
        "name": "Admin",
        "email": "admin@mail.com",
        "password": "admin123",
        "role": "admin",
    },
    {
        "name": "Employee 1",
        "email": "emp1@gmail.com",
        "password": "123456",
        "role": "employee",
    },
    {
        "name": "Employee 2",
        "email": "emp2@gmail.com",
        "password": "123456",
        "role": "employee",
    },
]


# ============================================================
# Password hashing
# ============================================================

password_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
)


def hash_password(password: str) -> str:
    """Generate a secure bcrypt password hash."""
    return password_context.hash(password)


def verify_password(
    plain_password: str,
    password_hash: str,
) -> bool:
    """Verify a plaintext password against a bcrypt hash."""

    if not plain_password or not password_hash:
        return False

    try:
        return password_context.verify(
            plain_password,
            password_hash,
        )
    except (ValueError, TypeError):
        return False


# ============================================================
# MongoDB
# ============================================================

def get_mongo_client() -> MongoClient:
    """Create a MongoDB client."""

    return MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        socketTimeoutMS=5000,
    )


def get_user_collection() -> Collection:
    """Return the authentication users collection."""

    client = get_mongo_client()

    database = client[MONGO_DB_NAME]

    collection = database[MONGO_USERS_COLLECTION]

    # Email must be unique.
    collection.create_index(
        "email",
        unique=True,
    )

    return collection


# ============================================================
# User lookup
# ============================================================

def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Find a user by normalized email address."""

    normalized_email = email.strip().lower()

    if not normalized_email:
        return None

    try:
        collection = get_user_collection()

        return collection.find_one(
            {
                "email": normalized_email,
            }
        )

    except PyMongoError as exc:
        print(f"MongoDB error while finding user: {exc}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        )


def get_user_by_id(user_id: str) -> dict[str, Any] | None:
    """Find a user by MongoDB ID."""

    try:
        collection = get_user_collection()

        # Your users may use ObjectId.
        if ObjectId.is_valid(user_id):
            user = collection.find_one(
                {
                    "_id": ObjectId(user_id),
                }
            )

            if user:
                return user

        # Supports string-based IDs as well.
        return collection.find_one(
            {
                "_id": user_id,
            }
        )

    except PyMongoError as exc:
        print(f"MongoDB error while finding user: {exc}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        )


# ============================================================
# Authentication
# ============================================================

def authenticate_user(
    email: str,
    password: str,
) -> dict[str, Any] | None:
    """
    Authenticate a user using credentials stored in MongoDB.

    No default users or hard-coded credentials are used.
    """

    user = get_user_by_email(email)

    if not user:
        return None

    password_hash = user.get("password_hash")

    if not password_hash:
        return None

    if not verify_password(
        password,
        password_hash,
    ):
        return None

    return user


def ensure_default_user() -> dict[str, Any] | None:
    """Create the default admin and employee users if they are missing."""

    try:
        collection = get_user_collection()
        created_users: list[dict[str, Any]] = []

        for user_seed in DEFAULT_USERS:
            email = str(user_seed["email"]).strip().lower()
            existing = collection.find_one({"email": email})
            if existing:
                created_users.append(existing)
                continue

            user = {
                "_id": ObjectId(),
                "name": user_seed["name"],
                "email": email,
                "password_hash": hash_password(str(user_seed["password"])),
                "role": user_seed["role"],
                "created_at": datetime.now(timezone.utc),
                "is_active": True,
            }
            collection.insert_one(user)
            created_users.append(user)

        return created_users[0] if created_users else None
    except PyMongoError:
        return None


# ============================================================
# JWT
# ============================================================

def create_access_token(
    user: dict[str, Any] | str,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a JWT access token for an authenticated user."""

    if isinstance(user, dict):
        user_id = str(user.get("_id"))
        payload = {
            "sub": user_id,
            "email": user.get("email"),
            "role": user.get("role", "employee"),
        }
    else:
        user_id = str(user)
        payload = {
            "sub": user_id,
        }

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES)

    payload.update({
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    })

    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(
    token: str,
) -> dict[str, Any]:
    """Decode and validate a JWT."""

    try:
        return jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token has expired.",
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
        )


# ============================================================
# Current authenticated user
# ============================================================

def get_current_user_from_token(
    authorization_header: str | None,
) -> dict[str, Any]:
    """Resolve the authenticated user from a Bearer JWT."""

    if not authorization_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header is required.",
        )

    scheme, _, token = authorization_header.partition(" ")

    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header.",
        )

    claims = decode_access_token(token)

    user_id = claims.get("sub")

    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
        )

    user = get_user_by_id(str(user_id))

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User no longer exists.",
        )

    return user


# ============================================================
# Role authorization
# ============================================================

def require_role(
    user: dict[str, Any],
    allowed_roles: set[str],
) -> dict[str, Any]:
    """Ensure the authenticated user has an allowed role."""

    role = user.get("role")

    if role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this resource.",
        )

    return user