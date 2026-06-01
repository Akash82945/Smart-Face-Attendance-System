"""Attendance services."""

import os
from datetime import datetime, timedelta

import pandas as pd

from config import ATTENDANCE_DIR, ATTENDANCE_FILE

ATTENDANCE_COLUMNS = [
    "Roll No",
    "Name",
    "Subject",
    "Date",
    "Time",
    "Month",
    "Year",
    "Status",
]


def _normalize_subject(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip()
    return "" if text.lower() in ("nan", "none", "<na>") else text


def _load_attendance_df():
    if os.path.exists(ATTENDANCE_FILE):
        df = pd.read_csv(ATTENDANCE_FILE)
        for col in ATTENDANCE_COLUMNS:
            if col not in df.columns:
                df[col] = "Confirmed" if col == "Status" else ""
        df["Subject"] = df["Subject"].apply(_normalize_subject)
        return df[ATTENDANCE_COLUMNS]
    return pd.DataFrame(columns=ATTENDANCE_COLUMNS)


def clean_attendance_file():
    os.makedirs(ATTENDANCE_DIR, exist_ok=True)
    df = _load_attendance_df()
    if df.empty:
        df.to_csv(ATTENDANCE_FILE, index=False)
        return

    df["Roll No"] = df["Roll No"].astype(str)
    df["Date"] = df["Date"].astype(str)

    df["Subject"] = df["Subject"].apply(_normalize_subject)
    df["Status"] = df["Status"].fillna("Pending")
    df = df.drop_duplicates(subset=["Roll No", "Date", "Subject"], keep="last")
    df = df.sort_values(by=["Date", "Roll No", "Subject", "Time"])
    df.to_csv(ATTENDANCE_FILE, index=False)


def mark_attendance(roll_no, name, subject, status="Pending"):
    os.makedirs(ATTENDANCE_DIR, exist_ok=True)
    now = datetime.now()
    date = now.strftime("%Y-%m-%d")
    time = now.strftime("%H:%M:%S")
    month = now.strftime("%B")
    year = now.strftime("%Y")
    subject = str(subject).strip() or "General"

    df = _load_attendance_df()
    same_student_subject = df[
        (df["Roll No"].astype(str) == str(roll_no))
        & (df["Date"].astype(str) == date)
        & (df["Subject"].astype(str).str.lower() == subject.lower())
    ].copy()
    if not same_student_subject.empty:
        last_row = same_student_subject.iloc[-1]
        try:
            last_dt = datetime.strptime(f"{last_row['Date']} {last_row['Time']}", "%Y-%m-%d %H:%M:%S")
            if now - last_dt < timedelta(hours=1):
                return False
        except (ValueError, TypeError):
            pass

    new_row = pd.DataFrame(
        [[roll_no, name, subject, date, time, month, year, status]],
        columns=df.columns,
    )
    df = pd.concat([df, new_row], ignore_index=True)
    df.to_csv(ATTENDANCE_FILE, index=False)
    clean_attendance_file()
    return True


def get_daily_summary(total_students):
    df = _load_attendance_df()
    if df.empty:
        return 0, 0, total_students

    today = datetime.now().strftime("%Y-%m-%d")
    today_df = df[df["Date"].astype(str) == today]
    present = today_df[today_df["Status"].isin(["Confirmed", "Present"])]["Roll No"].astype(str).nunique()
    pending = today_df[today_df["Status"] == "Pending"]["Roll No"].astype(str).nunique()
    absent = max(total_students - present, 0)
    return present, pending, absent


def confirm_student_attendance(roll_no, subject=None):
    df = _load_attendance_df()
    if df.empty:
        return False, "No attendance records found."

    today = datetime.now().strftime("%Y-%m-%d")
    mask = (df["Roll No"].astype(str) == str(roll_no)) & (df["Date"].astype(str) == today)
    if subject and str(subject).strip():
        mask = mask & (df["Subject"].astype(str).str.lower() == str(subject).strip().lower())
    if not mask.any():
        return False, "No attendance entry found for today."

    df.loc[mask, "Status"] = "Confirmed"
    df.to_csv(ATTENDANCE_FILE, index=False)
    clean_attendance_file()
    return True, "Attendance confirmed."
