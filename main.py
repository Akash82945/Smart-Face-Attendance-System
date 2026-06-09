"""Optional terminal CLI (web app is the primary interface)."""

from src.services.auth_service import authenticate, load_users
from src.services.dataset_service import collect_dataset
from src.services.recognition_service import start_recognition
from src.services.training_service import train_model


def main():
    print("=== VisionRoll Next Generation (CLI) ===")
    print("Login as: teacher / student")
    login_type = input("Enter role: ").strip().lower()

    username = input("Username: ").strip()
    password = input("Password: ").strip()

    is_authenticated, role = authenticate(username, password)
    if not is_authenticated:
        print("Access Denied!")
        return

    print(f"Login successful! Role: {role}")

    if login_type == "teacher":
        if role not in ("admin", "teacher"):
            print("Access denied. This account is not a teacher account.")
            return
        print("\n1. Register student (via web UI recommended)")
        print("2. Collect dataset samples (camera)")
        print("3. Train embedding gallery")
        print("4. Start live recognition")
        choice = input("Choice: ").strip()
        if choice == "2":
            roll = input("Roll no: ").strip()
            name = input("Name: ").strip()
            collect_dataset(name, roll)
        elif choice == "3":
            train_model()
        elif choice == "4":
            start_recognition()
        return

    if login_type == "student":
        if role != "student":
            print("Access denied. This account is not a student account.")
            return
        student_name = load_users().get(username, {}).get("name", "Student")
        print(f"\nStudent: {student_name}")
        print("Use the web dashboard to mark attendance and capture samples.")
        start_recognition(expected_roll=username)
        return

    print("Invalid role selection. Choose teacher or student.")


if __name__ == "__main__":
    main()
