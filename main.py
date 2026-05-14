
from core.auth import authenticate, load_users
from core.student_dashboard import student_dashboard
from core.teacher_dashboard import teacher_dashboard

print("=== SMART ATTENDANCE SYSTEM LOGIN ===")
print("Login as: teacher / student")
login_type = input("Enter role: ").strip().lower()

username = input("Username: ")
password = input("Password: ")

is_authenticated, role = authenticate(username, password)

if not is_authenticated:
    print("Access Denied!")
    exit()

print(f"Login successful! Role: {role}")

if login_type == "teacher":
    if role in ("admin", "teacher"):
        teacher_dashboard()
    else:
        print("Access denied. This account is not a teacher account.")

elif login_type == "student":
    if role == "student":
        users = load_users()
        student_name = users.get(username, {}).get("name", "Student")
        print("\n=== STUDENT DASHBOARD ===")
        student_dashboard(username, student_name=student_name)
    else:
        print("Access denied. This account is not a student account.")

else:
    print("Invalid role selection. Please choose teacher or student.")