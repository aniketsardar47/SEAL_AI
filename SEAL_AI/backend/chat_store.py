from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Any

from pymongo import MongoClient

from .config import MAX_CHAT_MESSAGES

MONGO_URI = os.getenv("SEAL_MONGODB_URI", "mongodb://localhost:27017")
MONGO_DB_NAME = os.getenv("SEAL_MONGODB_DB", "seal_ai")
MONGO_CHAT_COLLECTION = os.getenv("SEAL_MONGODB_CHAT_COLLECTION", "SEAL_CHATS")


def new_chat_id() -> str:
    return uuid.uuid4().hex[:12]


def make_title(text):
    x = " ".join(str(text or "").split())
    return (x[:42] + "…") if len(x) > 42 else (x or "New chat")


def get_chat_collection():
    client = MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        socketTimeoutMS=5000,
    )
    collection = client[MONGO_DB_NAME][MONGO_CHAT_COLLECTION]
    collection.create_index([("user_id", 1), ("updated_at", -1)])
    collection.create_index([("chat_id", 1), ("user_id", 1)])
    return collection


def _serialize_chat_payload(chat_id: str, title: str, messages: list[dict[str, Any]] | None, created_at=None, updated_at=None):
    now = datetime.now(timezone.utc)
    return {
        "id": chat_id,
        "title": title or "New chat",
        "created_at": created_at or now,
        "updated_at": updated_at or now,
        "messages": list(messages or [])[-MAX_CHAT_MESSAGES:],
    }


def save_chat_for_user(user_id: str, user_email: str, cid: str, title: str, messages: list[dict[str, Any]] | None):
    if not user_id:
        raise ValueError("user_id is required to save chats")

    chat_id = str(cid or new_chat_id())
    now = datetime.now(timezone.utc)
    collection = get_chat_collection()
    existing = collection.find_one({"chat_id": chat_id, "user_id": str(user_id)})

    payload = _serialize_chat_payload(
        chat_id,
        title,
        messages,
        created_at=existing.get("created_at") if existing else now,
        updated_at=now,
    )

    document = {
        "chat_id": chat_id,
        "user_id": str(user_id),
        "user_email": (user_email or "").strip().lower(),
        "title": payload["title"],
        "created_at": payload["created_at"],
        "updated_at": payload["updated_at"],
        "messages": payload["messages"],
    }

    if existing:
        collection.update_one({"_id": existing["_id"]}, {"$set": document})
    else:
        collection.insert_one(document)

    return {
        "id": chat_id,
        "title": payload["title"],
        "created_at": payload["created_at"],
        "updated_at": payload["updated_at"],
        "messages": payload["messages"],
    }


def load_chat_for_user(user_id: str, cid: str):
    collection = get_chat_collection()
    document = collection.find_one({"chat_id": str(cid), "user_id": str(user_id)})
    if not document:
        return None

    return {
        "id": document["chat_id"],
        "title": document.get("title") or "New chat",
        "created_at": document.get("created_at"),
        "updated_at": document.get("updated_at"),
        "messages": document.get("messages") or [],
    }


def list_chats_for_user(user_id: str):
    if not user_id:
        return []

    collection = get_chat_collection()
    documents = collection.find({"user_id": str(user_id)}).sort("updated_at", -1)
    out = []
    for document in documents:
        out.append({
            "id": document.get("chat_id"),
            "title": document.get("title") or "New chat",
            "updated_at": document.get("updated_at"),
        })
    return out


def delete_chat_for_user(user_id: str, cid: str):
    if not user_id:
        return False

    collection = get_chat_collection()
    result = collection.delete_one({"chat_id": str(cid), "user_id": str(user_id)})
    return result.deleted_count > 0


def save_chat(cid, title, messages):
    return save_chat_for_user("shared", "shared@local", cid, title, messages)


def load_chat(cid):
    return load_chat_for_user("shared", cid)


def list_chats():
    return list_chats_for_user("shared")


def delete_chat(cid):
    return delete_chat_for_user("shared", cid)
