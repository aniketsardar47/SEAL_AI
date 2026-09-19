from datetime import datetime, timezone
from getpass import getpass

from pymongo import MongoClient
from passlib.context import CryptContext


MONGO_URI = "mongodb://localhost:27017"
DATABASE_NAME = "seal_ai"
COLLECTION_NAME = "SEAL_AUTH"

password_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
)


client = MongoClient(MONGO_URI)

database = client[DATABASE_NAME]

users = database[COLLECTION_NAME]


name = input("Name: ").strip()
email = input("Email: ").strip().lower()
password = getpass("Password: ")

role = input(
    "Role (admin/employee): "
).strip().lower()


if role not in {"admin", "employee"}:
    raise ValueError(
        "Role must be admin or employee."
    )


if users.find_one({"email": email}):
    raise ValueError(
        "A user with this email already exists."
    )


user = {
    "name": name,
    "email": email,
    "password_hash": password_context.hash(password),
    "role": role,
    "created_at": datetime.now(timezone.utc),
    "is_active": True,
}


users.insert_one(user)

print("User created successfully.")