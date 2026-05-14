import pandas as pd
import os
from config import ATTENDANCE_FILE
from core.recognizer import start_recognition
from core.attendance import clean_attendance_file

def _print_simple_chart(title, labels, values):
    print(f"\n{title}")
    if not labels:
        print("No data available.")
        return
    max_val = max(values) if values else 0
    if max_val == 0:
        max_val = 1
    for label, value in zip(labels, values):
        bar_len = int((value / max_val) * 30)
        print(f"{label:>10} | {'#' * bar_len} ({value})")


def _load_student_records(roll_no):
    clean_attendance_file()
    if not os.path.exists(ATTENDANCE_FILE):
        return None
    df = pd.read_csv(ATTENDANCE_FILE)
    if df.empty:
        return None
    return df[df["Roll No"].astype(str) == str(roll_no)].copy()


def student_dashboard(roll_no, student_name="Student"):
    while True:
        print("\n===== STUDENT DASHBOARD =====")
        print("1. Mark Attendance (Face Scan)")
        print("2. View Daily Attendance")
        print("3. View Weekly Attendance")
        print("4. Exit")
        choice = input("Select option: ").strip()

        if choice == "1":
            subject = input("Enter Subject Name: ").strip()
            print("Starting face scan for attendance...")
            start_recognition(expected_roll=roll_no, subject=subject or "General")

        elif choice in ("2", "3"):
            student_records = _load_student_records(roll_no)
            if student_records is None or student_records.empty:
                print("No attendance records found for this student.")
                continue

            if "Status" not in student_records.columns:
                student_records["Status"] = "Confirmed"
            if "Subject" not in student_records.columns:
                student_records["Subject"] = "General"
            student_records["Subject"] = student_records["Subject"].fillna("General").astype(str)

            student_records["Date"] = pd.to_datetime(student_records["Date"], errors="coerce")
            student_records = student_records.dropna(subset=["Date"])
            student_records = student_records.sort_values("Date")
            student_records["Day"] = student_records["Date"].dt.strftime("%Y-%m-%d")
            student_records["Week"] = student_records["Date"].dt.strftime("%Y-W%U")

            print(f"\nStudent: {student_name} ({roll_no})")

            if choice == "2":
                daily = (
                    student_records[student_records["Status"] == "Confirmed"]
                    .groupby("Day")
                    .size()
                    .reset_index(name="Present")
                )
                print("\nDaily Attendance (Confirmed):")
                print(daily if not daily.empty else "No confirmed daily records.")
                if not daily.empty:
                    _print_simple_chart("Daily Chart", daily["Day"].tolist(), daily["Present"].tolist())

                daily_subject = (
                    student_records
                    .groupby(["Day", "Subject", "Status"])
                    .size()
                    .reset_index(name="Present")
                )
                print("\nDaily Subject-wise Attendance (All Status):")
                print(daily_subject if not daily_subject.empty else "No subject-wise daily records.")

                subject_totals = (
                    student_records[student_records["Status"] == "Confirmed"]
                    .groupby("Subject")
                    .size()
                    .reset_index(name="Present")
                    .sort_values("Present", ascending=False)
                )
                if not subject_totals.empty:
                    _print_simple_chart(
                        "Subject-wise Overall Chart",
                        subject_totals["Subject"].tolist(),
                        subject_totals["Present"].tolist()
                    )
            else:
                weekly = (
                    student_records[student_records["Status"] == "Confirmed"]
                    .groupby("Week")
                    .size()
                    .reset_index(name="Present")
                )
                print("\nWeekly Attendance (Confirmed):")
                print(weekly if not weekly.empty else "No confirmed weekly records.")
                if not weekly.empty:
                    _print_simple_chart("Weekly Chart", weekly["Week"].tolist(), weekly["Present"].tolist())

                weekly_subject = (
                    student_records
                    .groupby(["Week", "Subject", "Status"])
                    .size()
                    .reset_index(name="Present")
                )
                print("\nWeekly Subject-wise Attendance (All Status):")
                print(weekly_subject if not weekly_subject.empty else "No subject-wise weekly records.")

        elif choice == "4":
            break
        else:
            print("Invalid choice.")