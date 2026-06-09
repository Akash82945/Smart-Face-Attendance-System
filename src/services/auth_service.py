"""Authentication services."""

import hashlib
import json
import os

from config import BASE_DIR

USERS_FILE = os.path.join(BASE_DIR, "data", "users.json")
USER_BACKUP_DIR = os.path.join(BASE_DIR, "data", "User_Backup")
USER_BACKUP_FILE = os.path.join(USER_BACKUP_DIR, "users_credentials.json")


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def load_users():
    if not os.path.exists(USERS_FILE):
        return {}
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return {}


def save_users(users):
    os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)
    with open(USERS_FILE, "w", encoding="utf-8") as file:
        json.dump(users, file, indent=2)
    save_user_credentials_backup(users)


def save_user_credentials_backup(users):
    os.makedirs(USER_BACKUP_DIR, exist_ok=True)
    rows = []
    for username, data in users.items():
        rows.append(
            {
                "username": str(username),
                "role": data.get("role", ""),
                "name": data.get("name", ""),
                "password": data.get("password", ""),
            }
        )

    rows = sorted(rows, key=lambda x: x["username"])
    with open(USER_BACKUP_FILE, "w", encoding="utf-8") as file:
        json.dump({"users": rows}, file, indent=2)


def authenticate(username, password):
    users = load_users()

    if username in users:
        stored_hash = users[username]["password"]
        if stored_hash == hash_password(password):
            return True, users[username]["role"]

    return False, None


def register_student(roll_no, name, password, branch=None):
    users = load_users()
    key = str(roll_no).strip()

    if not key or not password.strip() or not name.strip():
        return False, "Roll no, name, and password are required."

    if key in users:
        return False, "Student already exists."

    entry = {
        "password": hash_password(password),
        "role": "student",
        "name": name.strip(),
    }
    if branch and str(branch).strip():
        entry["branch"] = str(branch).strip()
    users[key] = entry
    save_users(users)
    return True, "Student registered successfully."


def list_students():
    users = load_users()
    students = []
    for username, data in users.items():
        if data.get("role") == "student":
            students.append(
                {
                    "roll_no": username,
                    "name": data.get("name", ""),
                    "branch": data.get("branch", ""),
                }
            )
    return sorted(students, key=lambda x: x["roll_no"])


def delete_student(roll_no):
    """Remove student account, dataset samples, profile photo, and embedding rows."""
    import shutil

    from config import BASE_DIR, DATASET_DIR
    from src.services.embedding_db import delete_student_embeddings

    users = load_users()
    key = str(roll_no).strip()
    if not key:
        return False, "Roll number is required."
    if key not in users:
        return False, "Student not found."
    if users[key].get("role") != "student":
        return False, "Only student accounts can be deleted this way."

    # Remove dataset folder(s) matching roll prefix
    if os.path.isdir(DATASET_DIR):
        for entry in os.listdir(DATASET_DIR):
            path = os.path.join(DATASET_DIR, entry)
            if os.path.isdir(path) and entry.startswith(f"{key}_"):
                shutil.rmtree(path, ignore_errors=True)

    # Profile photo
    photo = os.path.join(BASE_DIR, "data", "Profile_Photos", f"{key}.jpg")
    if os.path.isfile(photo):
        try:
            os.remove(photo)
        except OSError:
            pass

    delete_student_embeddings(key)

    del users[key]
    save_users(users)
    return True, "Student deleted successfully."


def reset_password(username, role, name, new_password):
    users = load_users()
    key = str(username).strip()
    new_password = str(new_password).strip()
    name = str(name).strip()

    if not key or not role or not new_password:
        return False, "Username, role, and new password are required."
    if len(new_password) < 4:
        return False, "New password must be at least 4 characters."
    if key not in users:
        return False, "User not found."

    user = users[key]
    if user.get("role") != role:
        return False, "Role does not match this account."

    if role == "student":
        registered_name = str(user.get("name", "")).strip().lower()
        if not name or registered_name != name.lower():
            return False, "Student name does not match records."

    users[key]["password"] = hash_password(new_password)
    save_users(users)
    return True, "Password reset successful. Please login with new password."
