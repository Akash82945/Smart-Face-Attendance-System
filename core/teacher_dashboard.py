from core.auth import register_student, list_students
from core.dataset import collect_dataset
from core.trainer import train_model
from core.recognizer import start_recognition
from core.analytics import generate_excel_report
from core.attendance import get_daily_summary, confirm_student_attendance, clean_attendance_file


def _show_students():
    students = list_students()
    if not students:
        print("No students registered.")
        return
    print(f"\nTotal Students: {len(students)}")
    print("Roll No | Name")
    print("-" * 30)
    for s in students:
        print(f"{s['roll_no']} | {s['name']}")


def _show_today_status():
    total_students = len(list_students())
    present, pending, absent = get_daily_summary(total_students)
    print("\n===== TODAY STATUS =====")
    print(f"Total Students: {total_students}")
    print(f"Present (Confirmed): {present}")
    print(f"Pending Confirmation: {pending}")
    print(f"Absent: {absent}")


def teacher_dashboard():
    clean_attendance_file()
    while True:
        print("\n=== TEACHER DASHBOARD ===")
        print("1. Register Student")
        print("2. View All Students")
        print("3. Collect Dataset")
        print("4. Train Model")
        print("5. Start Attendance (Face Recognition)")
        print("6. Confirm Student Attendance")
        print("7. View Today Attendance Summary")
        print("8. Generate Excel Report")
        print("9. Exit")

        choice = input("Select option: ").strip()

        if choice == "1":
            roll = input("Enter Student Roll No: ").strip()
            name = input("Enter Student Name: ").strip()
            student_password = input("Set Student Password: ").strip()
            ok, message = register_student(roll, name, student_password)
            print(message)
            if ok:
                collect_now = input("Collect dataset now? (y/n): ").strip().lower()
                if collect_now == "y":
                    collect_dataset(name, roll)

        elif choice == "2":
            _show_students()

        elif choice == "3":
            name = input("Enter Name: ").strip()
            roll = input("Enter Roll No: ").strip()
            collect_dataset(name, roll)

        elif choice == "4":
            train_model()

        elif choice == "5":
            subject = input("Enter Subject Name: ").strip()
            start_recognition(subject=subject or "General")

        elif choice == "6":
            roll = input("Enter Roll No to confirm: ").strip()
            subject = input("Enter Subject to confirm (optional): ").strip()
            ok, message = confirm_student_attendance(roll, subject=subject or None)
            print(message)

        elif choice == "7":
            _show_today_status()

        elif choice == "8":
            generate_excel_report()

        elif choice == "9":
            break

        else:
            print("Invalid choice.")
