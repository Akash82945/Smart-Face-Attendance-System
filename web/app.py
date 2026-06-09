import base64
import os
import urllib.parse
from datetime import datetime
from typing import List

import cv2
import numpy as np
import pandas as pd
from fastapi import APIRouter, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from src.services.attendance_service import (
    ATTENDANCE_COLUMNS,
    clean_attendance_file,
    confirm_student_attendance,
    get_daily_summary,
    mark_attendance,
)
from src.services.auth_service import (
    authenticate,
    delete_student,
    list_students,
    load_users,
    register_student,
    reset_password,
)
from src.services.recognition_service import recognize_from_image_bytes
from src.services.training_service import train_model
from config import (
    COLLEGE_NAME,
    DATASET_DIR,
    DEFAULT_BRANCH,
    EMBEDDINGS_DB_PATH,
    EMBEDDINGS_DIR,
    SAMPLES_REQUIRED,
)
from src.api.face_routes import face_router
from src.services.embedding_service import get_embedding_store
from src.services.facenet_mtcnn_service import extract_largest_aligned_face_rgb

app = FastAPI(title="VisionRoll Next Generation")
SESSION_SECRET = os.getenv("SESSION_SECRET", "face-attendance-secret-key-change-this")
app.add_middleware(SessionMiddleware, secret_key=SESSION_SECRET)
ATTENDANCE_SESSION = {"active": False, "subject": "", "opened_by": "", "opened_at": ""}

# Minimal API for the Next.js dashboard deployment.
api = APIRouter(prefix="/api", tags=["api"])

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "web", "templates"))
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "web", "static")), name="static")
MEDIA_DIR = os.path.join(BASE_DIR, "data", "Profile_Photos")
os.makedirs(MEDIA_DIR, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")

# Handled below


def current_user(request: Request):
    user = request.session.get("user")
    if not user:
        return None
    return user


def require_role(request: Request, allowed_roles):
    user = current_user(request)
    if not user:
        return None, RedirectResponse(url="/", status_code=302)
    if user["role"] not in allowed_roles:
        return None, RedirectResponse(url="/", status_code=302)
    return user, None


def _attendance_df():
    clean_attendance_file()
    attendance_file = os.path.join(BASE_DIR, "data", "Attendance", "Attendance_Log.csv")
    if not os.path.exists(attendance_file):
        return pd.DataFrame(columns=ATTENDANCE_COLUMNS)
    df = pd.read_csv(attendance_file)
    for col in ATTENDANCE_COLUMNS:
        if col not in df.columns:
            df[col] = "" if col != "Status" else "Pending"
    return df[ATTENDANCE_COLUMNS]


def _save_attendance_df(df: pd.DataFrame):
    attendance_file = os.path.join(BASE_DIR, "data", "Attendance", "Attendance_Log.csv")
    df.to_csv(attendance_file, index=False)
    clean_attendance_file()


@api.get("/overview")
def api_overview():
    """Dashboard KPI summary."""
    users = load_users()
    students = [u for u in users.values() if u.get("role") == "student"]
    total_students = len(students)

    # Attendance log may be empty on fresh install.
    df = _attendance_df()
    today = datetime.now().strftime("%Y-%m-%d")
    today_df = df[df["Date"].astype(str) == today] if "Date" in df.columns else df.iloc[0:0]

    # Fallback: if no logs exist, approximate from users.
    present_today = (
        int(today_df["Status"].isin(["Confirmed", "Present"]).sum())
        if "Status" in today_df.columns
        else 0
    )
    absent_today = max(0, total_students - present_today)

    return {
        "totalStudents": total_students,
        "todaysAttendance": int(len(today_df)),
        "presentStudents": present_today,
        "absentStudents": absent_today,
    }


@api.get("/student-table")
def api_student_table(q: str = "", department: str = "", page: int = 1, pageSize: int = 10, sort: str = "name", dir: str = "asc"):
    """Students list for table."""
    users = load_users()
    rows = []
    for username, u in users.items():
        if u.get("role") != "student":
            continue
        dept = str(u.get("department") or u.get("dept") or "CSE")
        name = str(u.get("name") or username)
        rows.append(
            {
                "id": f"STU-{username}",
                "name": name,
                "department": dept,
                "lastAttendanceAt": "",
                "status": "Absent",
            }
        )

    ql = q.strip().lower()
    if department:
        rows = [r for r in rows if str(r["department"]).lower() == department.lower()]
    if ql:
        rows = [r for r in rows if ql in r["id"].lower() or ql in r["name"].lower() or ql in str(r["department"]).lower()]

    reverse = (dir or "asc").lower() == "desc"
    sort_key = sort if sort in {"id", "name", "department", "lastAttendanceAt", "status"} else "name"
    rows.sort(key=lambda r: str(r.get(sort_key, "")).lower(), reverse=reverse)

    total = len(rows)
    page = max(1, int(page))
    pageSize = max(1, min(100, int(pageSize)))
    start = (page - 1) * pageSize
    return {"items": rows[start : start + pageSize], "total": total, "page": page, "pageSize": pageSize}


@api.get("/attendance/logs")
def api_attendance_logs(limit: int = 100):
    df = _attendance_df()
    items = []
    if len(df) > 0:
        # Expect columns like: Name, Date, Time, Status, Confidence (may vary)
        for _, row in df.tail(int(limit)).iterrows():
            items.append(
                {
                    "studentName": str(row.get("Name", row.get("Student Name", ""))),
                    "date": str(row.get("Date", "")),
                    "time": str(row.get("Time", "")),
                    "status": str(row.get("Status", "Present")),
                    "confidence": float(row.get("Confidence", row.get("Confidence %", 0)) or 0),
                }
            )
    return {"items": list(reversed(items))}


@api.get("/analytics/weekly")
def api_weekly():
    """Last 7 days present/absent counts (simple)."""
    df = _attendance_df()
    # Build a simple 7-day window using existing logs if present; otherwise return zeros.
    days = []
    for i in range(6, -1, -1):
        d = (datetime.now() - pd.Timedelta(days=i)).strftime("%Y-%m-%d")
        day_name = (datetime.now() - pd.Timedelta(days=i)).strftime("%a")
        ddf = df[df["Date"].astype(str) == d] if "Date" in df.columns else df.iloc[0:0]
        present = (
            int(ddf["Status"].isin(["Confirmed", "Present"]).sum())
            if "Status" in ddf.columns
            else 0
        )
        total = int(len(ddf))
        days.append({"day": day_name, "present": present, "absent": max(0, total - present)})
    return {"items": days}


@api.get("/analytics/monthly")
def api_monthly():
    """Monthly attendance rate trend (mock-ish from logs)."""
    df = _attendance_df()
    out = []
    for m in range(1, 13):
        month_name = datetime(2026, m, 1).strftime("%b")
        mdf = df[df["Date"].astype(str).str.startswith(f"{datetime.now().year}-{m:02d}")] if "Date" in df.columns and len(df) else df.iloc[0:0]
        if len(mdf) == 0:
            out.append({"month": month_name, "attendanceRate": 0})
            continue
        present = (
            int(mdf["Status"].isin(["Confirmed", "Present"]).sum())
            if "Status" in mdf.columns
            else 0
        )
        rate = round((present / max(1, len(mdf))) * 100)
        out.append({"month": month_name, "attendanceRate": rate})
    return {"items": out}


@api.get("/notifications")
def api_notifications(limit: int = 10):
    """Recent alerts built from latest logs."""
    df = _attendance_df()
    items = []
    if len(df) > 0:
        for _, row in df.tail(int(limit)).iterrows():
            name = str(row.get("Name", row.get("Student Name", "Student")))
            time = str(row.get("Time", ""))
            items.append(f"{name} marked present at {time}")
    return {"items": list(reversed(items))}


app.include_router(api)
app.include_router(face_router, prefix="/api")


def _embeddings_ready() -> bool:
    return get_embedding_store().gallery_ready() or os.path.exists(EMBEDDINGS_DB_PATH)


@app.get("/")
def login_page(request: Request):
    if current_user(request):
        role = request.session["user"]["role"]
        if role in ("admin", "teacher"):
            return RedirectResponse(url="/admin/dashboard", status_code=302)
        return RedirectResponse(url="/student/dashboard", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@app.get("/forgot-password")
def forgot_password_page(request: Request):
    return templates.TemplateResponse(
        "forgot_password.html",
        {"request": request, "error": None, "success": None},
    )


@app.post("/forgot-password")
def forgot_password(
    request: Request,
    username: str = Form(...),
    role: str = Form(...),
    name: str = Form(""),
    new_password: str = Form(...),
):
    ok, message = reset_password(
        username=username.strip(),
        role=role.strip(),
        name=name.strip(),
        new_password=new_password.strip(),
    )
    if not ok:
        return templates.TemplateResponse(
            "forgot_password.html",
            {"request": request, "error": message, "success": None},
            status_code=400,
        )
    return templates.TemplateResponse(
        "forgot_password.html",
        {"request": request, "error": None, "success": message},
    )


@app.post("/login")
def login(request: Request, login_type: str = Form(...), username: str = Form(...), password: str = Form(...)):
    ok, role = authenticate(username.strip(), password.strip())
    if not ok:
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Invalid credentials."},
            status_code=400,
        )

    if login_type == "admin" and role != "admin":
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "This account is not an admin account."},
            status_code=403,
        )
    # "Teacher" and "Admin" use the same admin dashboard in this app.
    if login_type == "teacher" and role not in ("admin", "teacher"):
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "This account is not an admin account."},
            status_code=403,
        )
    if login_type == "student" and role != "student":
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "This account is not a student account."},
            status_code=403,
        )

    users = load_users()
    request.session["user"] = {
        "username": username.strip(),
        "role": role,
        "name": users.get(username.strip(), {}).get("name", username.strip()),
    }

    if role in ("admin", "teacher"):
        return RedirectResponse(url="/admin/dashboard", status_code=302)
    return RedirectResponse(url="/student/dashboard", status_code=302)


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=302)


@app.get("/teacher/dashboard")
def teacher_dashboard(request: Request):
    user, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return redirect
    # Teacher and Admin share the same dashboard.
    return RedirectResponse(url="/admin/dashboard", status_code=302)


@app.get("/student/dashboard")
async def student_dashboard(request: Request):
    try:
        user, redirect = require_role(request, ("student",))
        if redirect: return redirect
        
        stats = {
            "total_present": 0, "total_absent": 0, "sample_count": 0,
            "required_samples": 40, "ready_for_training": False
        }
        
        try:
            roll_no = str(user.get("username", ""))
            df = _attendance_df()
            if not df.empty:
                sdf = df[df["Roll No"].astype(str) == roll_no]
                stats["total_present"] = int(sdf[sdf["Status"].isin(["Confirmed", "Present"])].shape[0])
                stats["total_absent"] = int(sdf[sdf["Status"] == "Absent"].shape[0])
            
            f_stats = _student_sample_stats(roll_no, user.get("name", roll_no))
            if f_stats: stats.update(f_stats)
        except Exception as inner_e:
            print(f"Inner student stats error: {inner_e}")
            
        return templates.TemplateResponse("student_dashboard.html", {"request": request, "user": user, "stats": stats})
    except Exception as e:
        print(f"CRITICAL Dashboard Error: {e}")
        return Response(content=f"Dashboard Error: {str(e)}", status_code=500)


@app.get("/student/profile")
async def student_profile_page(request: Request):
    user, redirect = require_role(request, ("student",))
    if redirect:
        return redirect
    return templates.TemplateResponse(
        "student_profile.html",
        {
            "request": request,
            "user": user,
            "college_name": COLLEGE_NAME,
            "default_branch": DEFAULT_BRANCH,
        },
    )

def _get_student_context_stats(user):
    stats = {
        "total_present": 0,
        "total_absent": 0,
        "sample_count": 0,
        "required_samples": 40,
        "ready_for_training": False
    }
    try:
        roll_no = str(user.get("username", ""))
        df = _attendance_df()
        if not df.empty:
            sdf = df[df["Roll No"].astype(str) == roll_no]
            stats["total_present"] = int(sdf[sdf["Status"].isin(["Confirmed", "Present"])].shape[0])
            stats["total_absent"] = int(sdf[sdf["Status"] == "Absent"].shape[0])
        
        f_stats = _student_sample_stats(roll_no, user.get("name", roll_no))
        if f_stats:
            stats.update(f_stats)
    except:
        pass
    return stats


@app.get("/api/students")
def api_students(request: Request):
    _, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)
    students = []
    for s in list_students():
        roll_no = str(s.get("roll_no", ""))
        has_photo = os.path.exists(_profile_photo_path(roll_no))
        students.append(
            {
                "roll_no": roll_no,
                "name": s.get("name", ""),
                "photo_url": f"/media/{roll_no}.jpg?ts={int(datetime.now().timestamp())}" if has_photo else "",
            }
        )
    return {"ok": True, "students": students}


@app.post("/api/students/register")
def api_register_student(
    request: Request,
    roll_no: str = Form(...),
    name: str = Form(...),
    password: str = Form(...),
    branch: str = Form(""),
):
    _, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)
    ok, message = register_student(roll_no, name, password, branch=branch or None)
    return {"ok": ok, "message": message}


@app.get("/api/attendance/today-summary")
def api_today_summary(request: Request):
    _, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)
    total_students = len(list_students())
    present, pending, absent = get_daily_summary(total_students)
    return {
        "ok": True,
        "total_students": total_students,
        "present_confirmed": present,
        "pending": pending,
        "absent": absent,
    }


@app.post("/api/attendance/confirm")
def api_confirm_attendance(request: Request, roll_no: str = Form(...), subject: str = Form("")):
    _, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)
    ok, message = confirm_student_attendance(roll_no, subject=subject or None)
    return {"ok": ok, "message": message}


@app.get("/api/attendance/today-students")
def api_today_students(request: Request, subject: str = ""):
    _, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    students = list_students()
    today = datetime.now().strftime("%Y-%m-%d")
    subject = subject.strip()
    df = _attendance_df()
    tdf = df[df["Date"].astype(str) == today].copy()
    if subject:
        tdf = tdf[tdf["Subject"].astype(str).str.lower() == subject.lower()]

    rows = []
    for s in students:
        roll_no = str(s.get("roll_no", ""))
        sdf = tdf[tdf["Roll No"].astype(str) == roll_no]
        if not sdf.empty and (sdf["Status"] == "Confirmed").any():
            status = "Present"
        elif not sdf.empty and (sdf["Status"] == "Pending").any():
            status = "Pending"
        elif not sdf.empty and (sdf["Status"] == "Absent").any():
            status = "Absent"
        else:
            status = "Absent"

        rows.append(
            {
                "roll_no": roll_no,
                "name": s.get("name", ""),
                "status": status,
            }
        )

    return {"ok": True, "today": today, "subject": subject, "students": rows}


@app.post("/api/attendance/manual-status")
def api_manual_status(
    request: Request,
    roll_no: str = Form(...),
    status: str = Form(...),
    subject: str = Form(""),
):
    _, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    status = status.strip().title()
    if status not in ("Confirmed", "Absent"):
        return {"ok": False, "message": "Unsupported status."}

    users = load_users()
    key = str(roll_no).strip()
    if key not in users or users.get(key, {}).get("role") != "student":
        return {"ok": False, "message": "Student not found."}

    student_name = users.get(key, {}).get("name", key)
    subject = subject.strip() or (ATTENDANCE_SESSION["subject"] or "General")
    today = datetime.now().strftime("%Y-%m-%d")
    now_time = datetime.now().strftime("%H:%M:%S")
    month = datetime.now().strftime("%B")
    year = datetime.now().strftime("%Y")

    df = _attendance_df()
    mask = (df["Roll No"].astype(str) == key) & (df["Date"].astype(str) == today)
    if subject:
        mask = mask & (df["Subject"].astype(str).str.lower() == subject.lower())

    if mask.any():
        df.loc[mask, "Status"] = status
    else:
        new_row = pd.DataFrame(
            [[key, student_name, subject, today, now_time, month, year, status]],
            columns=ATTENDANCE_COLUMNS,
        )
        df = pd.concat([df, new_row], ignore_index=True)

    _save_attendance_df(df)
    return {"ok": True, "message": f"{student_name} set to {status}."}


@app.get("/api/attendance/session")
def api_attendance_session(request: Request):
    _, redirect = require_role(request, ("student", "admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)
    return {"ok": True, "session": ATTENDANCE_SESSION}


@app.post("/api/attendance/session/start")
def api_start_attendance_session(request: Request, subject: str = Form(...)):
    user, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    subject = subject.strip()
    if not subject:
        return {"ok": False, "message": "Subject is required."}

    ATTENDANCE_SESSION["active"] = True
    ATTENDANCE_SESSION["subject"] = subject
    ATTENDANCE_SESSION["opened_by"] = user.get("username", "")
    ATTENDANCE_SESSION["opened_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return {"ok": True, "message": f"Attendance enabled for subject: {subject}", "session": ATTENDANCE_SESSION}


@app.post("/api/attendance/session/stop")
def api_stop_attendance_session(request: Request):
    _, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    ATTENDANCE_SESSION["active"] = False
    ATTENDANCE_SESSION["subject"] = ""
    ATTENDANCE_SESSION["opened_by"] = ""
    ATTENDANCE_SESSION["opened_at"] = ""
    return {"ok": True, "message": "Attendance permission disabled.", "session": ATTENDANCE_SESSION}


def _decode_data_url(data_url: str):
    if "," in data_url:
        _, encoded = data_url.split(",", 1)
    else:
        encoded = data_url
    return base64.b64decode(encoded)


def _safe_name(value: str):
    return "".join(ch if ch.isalnum() or ch in (" ", "-", "_") else "_" for ch in value).strip().replace(" ", "_")


def _profile_photo_path(roll_no: str):
    return os.path.join(MEDIA_DIR, f"{roll_no}.jpg")


def _student_sample_stats(roll_no: str, student_name: str):
    prefix = f"{roll_no}_"
    exact_folder = os.path.join(DATASET_DIR, f"{roll_no}_{_safe_name(student_name)}")
    candidates = []
    if os.path.isdir(exact_folder):
        candidates.append(exact_folder)
    if os.path.isdir(DATASET_DIR):
        for entry in os.listdir(DATASET_DIR):
            path = os.path.join(DATASET_DIR, entry)
            if os.path.isdir(path) and entry.startswith(prefix) and path not in candidates:
                candidates.append(path)

    sample_count = 0
    for folder in candidates:
        count = len([f for f in os.listdir(folder) if f.lower().endswith(".jpg")])
        if count > sample_count:
            sample_count = count

    return {
        "sample_count": sample_count,
        "required_samples": SAMPLES_REQUIRED,
        "ready_for_training": sample_count >= SAMPLES_REQUIRED,
    }


@app.post("/api/attendance/mark")
async def api_mark_attendance(
    request: Request,
    image_data: str = Form(""),
    image_data_2: str = Form(""),
    image_data_3: str = Form(""),
    image_file: UploadFile = None,
):
    user, redirect = require_role(request, ("student", "admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    img_bytes = b""
    if image_file is not None:
        img_bytes = await image_file.read()
    elif image_data:
        try:
            img_bytes = _decode_data_url(image_data)
        except Exception:
            return {"ok": False, "message": "Invalid image payload."}

    if not img_bytes:
        return {"ok": False, "message": "Image is required."}

    extra_bytes: list[bytes] = []
    for extra_data in (image_data_2, image_data_3):
        if not extra_data:
            continue
        try:
            extra_bytes.append(_decode_data_url(extra_data))
        except Exception:
            return {"ok": False, "message": "Invalid liveness frame payload."}

    if not ATTENDANCE_SESSION["active"]:
        return {"ok": False, "message": "Attendance is closed. Wait for teacher permission."}
    subject = ATTENDANCE_SESSION["subject"] or "General"

    expected_roll = user["username"] if user["role"] == "student" else None
    result = recognize_from_image_bytes(img_bytes, expected_roll=expected_roll, extra_image_bytes=extra_bytes)
    if not result.get("ok"):
        return result

    users = load_users()
    roll_key = str(result["roll_no"])
    display_name = users.get(roll_key, {}).get("name") or result.get("name") or roll_key
    marked = mark_attendance(roll_key, display_name, subject=subject, status="Pending")
    if not marked:
        return {"ok": False, "message": "Duplicate attendance blocked for 1 hour in this subject."}
    return {
        "ok": True,
        "message": f"Attendance marked for {result['name']} in {subject} (Pending confirmation).",
        "roll_no": result["roll_no"],
        "name": result["name"],
        "confidence": result["confidence"],
    }


@app.post("/api/dataset/capture-sample")
def api_capture_sample(request: Request, image_data: str = Form(...)):
    user, redirect = require_role(request, ("student",))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    try:
        img_bytes = _decode_data_url(image_data)
    except Exception:
        return {"ok": False, "message": "Invalid image payload."}

    np_arr = np.frombuffer(img_bytes, dtype=np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        return {"ok": False, "message": "Invalid image data."}

    aligned = extract_largest_aligned_face_rgb(frame)
    if aligned is None:
        return {"ok": False, "message": "No face detected. Look at camera and retry."}

    users = load_users()
    roll_no = str(user["username"])
    student_name = users.get(roll_no, {}).get("name", roll_no)
    folder = os.path.join(DATASET_DIR, f"{roll_no}_{_safe_name(student_name)}")
    os.makedirs(folder, exist_ok=True)

    sample_count = len([f for f in os.listdir(folder) if f.lower().endswith(".jpg")])
    next_count = sample_count + 1
    # Save aligned RGB as a BGR JPG (OpenCV standard)
    cv2.imwrite(os.path.join(folder, f"{roll_no}_{next_count}.jpg"), aligned[:, :, ::-1])

    remaining = max(0, SAMPLES_REQUIRED - next_count)
    done = next_count >= SAMPLES_REQUIRED
    return {
        "ok": True,
        "message": "Sample captured." if not done else "Sample captured. You have enough samples.",
        "sample_count": next_count,
        "required": SAMPLES_REQUIRED,
        "remaining": remaining,
        "ready_for_training": done,
    }


@app.post("/api/model/train")
def api_train_model(request: Request):
    _, redirect = require_role(request, ("admin", "teacher"))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    train_model()
    if not _embeddings_ready():
        return {"ok": False, "message": "Embeddings not built. Ensure student samples exist first."}
    return {"ok": True, "message": "Model trained successfully."}


@app.get("/api/student/profile")
def api_student_profile(request: Request):
    user, redirect = require_role(request, ("student",))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    try:
        roll_no = str(user.get("username", ""))
        users = load_users()
        student = users.get(roll_no, {})
        student_name = student.get("name", user.get("name", roll_no))
        branch = str(student.get("branch", "") or "").strip() or DEFAULT_BRANCH
        photo_exists = os.path.exists(_profile_photo_path(roll_no))
        
        sample_stats = _student_sample_stats(roll_no, student_name)
        if not sample_stats:
            sample_stats = {"sample_count": 0, "required_samples": 40, "ready_for_training": False}
            
        return {
            "ok": True,
            "profile": {
                "roll_no": roll_no,
                "name": student_name,
                "branch": branch,
                "college_name": COLLEGE_NAME,
                "photo_url": f"/media/{roll_no}.jpg?ts={int(datetime.now().timestamp())}" if photo_exists else "",
                **sample_stats,
            },
        }
    except Exception as e:
        print(f"ERROR in api_student_profile: {e}")
        return {
            "ok": True,
            "profile": {
                "roll_no": str(user.get("username", "")),
                "name": str(user.get("name", "Student")),
                "branch": DEFAULT_BRANCH,
                "college_name": COLLEGE_NAME,
                "photo_url": "",
                "sample_count": 0,
                "required_samples": 40,
                "ready_for_training": False
            }
        }


@app.post("/api/student/profile-photo")
async def api_student_profile_photo(request: Request, image_file: UploadFile):
    user, redirect = require_role(request, ("student",))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    if image_file is None:
        return {"ok": False, "message": "Image file is required."}
    if image_file.content_type and not image_file.content_type.startswith("image/"):
        return {"ok": False, "message": "Only image files are allowed."}

    roll_no = str(user["username"])
    img_bytes = await image_file.read()
    if not img_bytes:
        return {"ok": False, "message": "Uploaded image is empty."}

    np_arr = np.frombuffer(img_bytes, dtype=np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        return {"ok": False, "message": "Invalid image file."}

    photo_file = _profile_photo_path(roll_no)
    cv2.imwrite(photo_file, frame)
    return {
        "ok": True,
        "message": "Profile photo updated successfully.",
        "photo_url": f"/media/{roll_no}.jpg?ts={int(datetime.now().timestamp())}",
    }


@app.get("/api/attendance/my-today-status")
def api_my_today_status(request: Request):
    """Return the logged-in student's attendance status for today."""
    user, redirect = require_role(request, ("student",))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    roll_no = str(user["username"])
    today = datetime.now().strftime("%Y-%m-%d")
    df = _attendance_df()
    tdf = df[(df["Roll No"].astype(str) == roll_no) & (df["Date"].astype(str) == today)].copy()

    if tdf.empty:
        return {
            "ok": True,
            "marked": False,
            "status": "Not Marked",
            "subject": "",
            "time": "",
            "records": [],
        }

    records = []
    for _, row in tdf.iterrows():
        records.append({
            "subject": str(row.get("Subject", "")),
            "status": str(row.get("Status", "")),
            "time": str(row.get("Time", "")),
        })

    # Overall status: pick best status
    statuses = tdf["Status"].tolist()
    if "Confirmed" in statuses or "Present" in statuses:
        overall = "Present"
    elif "Pending" in statuses:
        overall = "Pending"
    else:
        overall = str(statuses[0]) if statuses else "Not Marked"

    latest = tdf.iloc[-1]
    return {
        "ok": True,
        "marked": True,
        "status": overall,
        "subject": str(latest.get("Subject", "")),
        "time": str(latest.get("Time", "")),
        "records": records,
    }


@app.get("/api/attendance/student-summary")
def api_student_summary(request: Request):
    user, redirect = require_role(request, ("student",))
    if redirect:
        return JSONResponse({"ok": False, "message": "Unauthorized"}, status_code=401)

    roll_no = user["username"]
    df = _attendance_df()
    sdf = df[df["Roll No"].astype(str) == str(roll_no)].copy()
    if sdf.empty:
        return {"ok": True, "daily": [], "weekly": [], "daily_subject": [], "weekly_subject": []}

    sdf["Date"] = pd.to_datetime(sdf["Date"], errors="coerce")
    sdf = sdf.dropna(subset=["Date"])
    sdf["Day"] = sdf["Date"].dt.strftime("%Y-%m-%d")
    sdf["Week"] = sdf["Date"].dt.strftime("%Y-W%U")

    daily = (
        sdf[sdf["Status"].isin(["Confirmed", "Present"])].groupby("Day").size().reset_index(name="present").to_dict("records")
    )
    weekly = (
        sdf[sdf["Status"].isin(["Confirmed", "Present"])].groupby("Week").size().reset_index(name="present").to_dict("records")
    )
    daily_subject = (
        sdf.groupby(["Day", "Subject", "Status"]).size().reset_index(name="count").to_dict("records")
    )
    weekly_subject = (
        sdf.groupby(["Week", "Subject", "Status"]).size().reset_index(name="count").to_dict("records")
    )

    return {
        "ok": True,
        "today": datetime.now().strftime("%Y-%m-%d"),
        "daily": daily,
        "weekly": weekly,
        "daily_subject": daily_subject,
        "weekly_subject": weekly_subject,
    }


# --- Admin dashboard (HTML + Bootstrap; role: admin only) ---


def require_admin(request: Request):
    # Treat "teacher" as admin in this project (single shared admin panel).
    return require_role(request, ("admin", "teacher"))


def _admin_stats():
    total = len(list_students())
    present, pending, absent = get_daily_summary(total)
    return {
        "total_students": total,
        "present_confirmed": present,
        "pending": pending,
        "absent": absent,
        "embeddings_ready": os.path.exists(EMBEDDINGS_DB_PATH),
    }


def _students_for_admin():
    rows = []
    for s in list_students():
        roll_no = str(s.get("roll_no", ""))
        has_photo = os.path.exists(_profile_photo_path(roll_no))
        stats = _student_sample_stats(roll_no, s.get("name", ""))
        rows.append(
            {
                "roll_no": roll_no,
                "name": s.get("name", ""),
                "photo_url": f"/media/{roll_no}.jpg?ts={int(datetime.now().timestamp())}" if has_photo else "",
                **stats,
            }
        )
    return rows


@app.get("/admin/dashboard")
def admin_dashboard_page(request: Request, msg: str = "", ok: str = ""):
    user, redirect = require_admin(request)
    if redirect:
        return redirect
    stats = _admin_stats()
    return templates.TemplateResponse(
        "admin_dashboard.html",
        {
            "request": request,
            "user": user,
            "stats": stats,
            "flash_msg": msg,
            "flash_ok": (ok == "1") if msg else False,
            "active": "dash",
        },
    )


@app.get("/admin/students")
def admin_students_page(request: Request, msg: str = "", ok: str = ""):
    user, redirect = require_admin(request)
    if redirect:
        return redirect
    students = _students_for_admin()
    return templates.TemplateResponse(
        "admin_students.html",
        {
            "request": request,
            "user": user,
            "students": students,
            "flash_msg": msg,
            "flash_ok": (ok == "1") if msg else False,
            "active": "students",
        },
    )


@app.post("/admin/students/add")
def admin_add_student_form(
    request: Request,
    roll_no: str = Form(...),
    name: str = Form(...),
    password: str = Form(...),
):
    _, redirect = require_admin(request)
    if redirect:
        return redirect
    ok, message = register_student(roll_no, name, password)
    q = urllib.parse.urlencode({"msg": message, "ok": "1" if ok else "0"})
    return RedirectResponse(url=f"/admin/students?{q}", status_code=302)


@app.post("/admin/students/delete")
def admin_delete_student_form(request: Request, roll_no: str = Form(...)):
    _, redirect = require_admin(request)
    if redirect:
        return redirect
    ok, message = delete_student(roll_no)
    q = urllib.parse.urlencode({"msg": message, "ok": "1" if ok else "0"})
    return RedirectResponse(url=f"/admin/students?{q}", status_code=302)


@app.post("/admin/students/photo")
async def admin_upload_student_photo(
    request: Request,
    roll_no: str = Form(...),
    image_file: UploadFile = File(...),
):
    _, redirect = require_admin(request)
    if redirect:
        return redirect

    users = load_users()
    key = str(roll_no).strip()
    if key not in users or users[key].get("role") != "student":
        q = urllib.parse.urlencode({"msg": "Student not found.", "ok": "0"})
        return RedirectResponse(url=f"/admin/students?{q}", status_code=302)

    img_bytes = await image_file.read()
    if not img_bytes:
        q = urllib.parse.urlencode({"msg": "Empty file.", "ok": "0"})
        return RedirectResponse(url=f"/admin/students?{q}", status_code=302)

    np_arr = np.frombuffer(img_bytes, dtype=np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        q = urllib.parse.urlencode({"msg": "Invalid image file.", "ok": "0"})
        return RedirectResponse(url=f"/admin/students?{q}", status_code=302)

    cv2.imwrite(_profile_photo_path(key), frame)
    q = urllib.parse.urlencode({"msg": f"Photo saved for roll {key}.", "ok": "1"})
    return RedirectResponse(url=f"/admin/students?{q}", status_code=302)


@app.post("/admin/students/samples")
async def admin_upload_student_samples(
    request: Request,
    roll_no: str = Form(...),
    image_files: List[UploadFile] = File(...),
):
    """Upload one or more training samples into data/Dataset/<roll>_<name>/ as aligned face crops."""
    _, redirect = require_admin(request)
    if redirect:
        return redirect

    users = load_users()
    key = str(roll_no).strip()
    if key not in users or users[key].get("role") != "student":
        q = urllib.parse.urlencode({"msg": "Student not found.", "ok": "0"})
        return RedirectResponse(url=f"/admin/students?{q}", status_code=302)

    student_name = users.get(key, {}).get("name", key)
    folder = os.path.join(DATASET_DIR, f"{key}_{_safe_name(student_name)}")
    os.makedirs(folder, exist_ok=True)

    existing = len([f for f in os.listdir(folder) if f.lower().endswith(".jpg")])
    saved = 0
    skipped = 0
    for uf in image_files or []:
        if uf is None:
            continue
        if uf.content_type and not uf.content_type.startswith("image/"):
            skipped += 1
            continue
        data = await uf.read()
        if not data:
            skipped += 1
            continue
        np_arr = np.frombuffer(data, dtype=np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if frame is None:
            skipped += 1
            continue
        aligned = extract_largest_aligned_face_rgb(frame)
        if aligned is None:
            skipped += 1
            continue
        existing += 1
        out_path = os.path.join(folder, f"{key}_{existing}.jpg")
        cv2.imwrite(out_path, aligned[:, :, ::-1])
        saved += 1

    stats = _student_sample_stats(key, student_name)
    if saved == 0:
        q = urllib.parse.urlencode(
            {
                "msg": f"No samples saved. Ensure images contain a clear face. Skipped: {skipped}.",
                "ok": "0",
            }
        )
        return RedirectResponse(url=f"/admin/students?{q}", status_code=302)

    q = urllib.parse.urlencode(
        {
            "msg": f"Saved {saved} sample(s) for {student_name} (roll {key}). "
            f"Now {stats['sample_count']}/{stats['required_samples']} samples.",
            "ok": "1",
        }
    )
    return RedirectResponse(url=f"/admin/students?{q}", status_code=302)


@app.post("/admin/model/train")
def admin_train_model_form(request: Request):
    _, redirect = require_admin(request)
    if redirect:
        return redirect
    train_model()
    if not _embeddings_ready():
        q = urllib.parse.urlencode(
            {"msg": "Embeddings not built. Add face samples in Dataset folders first.", "ok": "0"}
        )
        return RedirectResponse(url=f"/admin/dashboard?{q}", status_code=302)
    q = urllib.parse.urlencode({"msg": "Embedding model (gallery) built successfully.", "ok": "1"})
    return RedirectResponse(url=f"/admin/dashboard?{q}", status_code=302)


@app.get("/admin/attendance")
def admin_attendance_analytics(request: Request, msg: str = "", ok: str = ""):
    user, redirect = require_admin(request)
    if redirect:
        return redirect
    df = _attendance_df()
    total = len(list_students())
    present, pending, absent = get_daily_summary(total)
    today = datetime.now().strftime("%Y-%m-%d")
    today_df = df[df["Date"].astype(str) == today] if not df.empty else df

    by_subject = []
    if not today_df.empty:
        by_subject = (
            today_df.groupby(["Subject", "Status"]).size().reset_index(name="count").to_dict("records")
        )

    recent = df.tail(200).iloc[::-1] if not df.empty else df
    recent_rows = recent.to_dict("records") if not recent.empty else []

    return templates.TemplateResponse(
        "admin_attendance.html",
        {
            "request": request,
            "user": user,
            "flash_msg": msg,
            "flash_ok": (ok == "1") if msg else False,
            "active": "attendance",
            "total_students": total,
            "present": present,
            "pending": pending,
            "absent": absent,
            "today": today,
            "by_subject": by_subject,
            "recent_rows": recent_rows,
            "row_count": len(df),
        },
    )


@app.get("/admin/reports/attendance.csv")
def admin_download_attendance_csv(
    request: Request,
    date_from: str = "",
    date_to: str = "",
):
    _, redirect = require_admin(request)
    if redirect:
        return redirect

    df = _attendance_df()
    if not df.empty:
        if date_from.strip():
            df = df[df["Date"].astype(str) >= date_from.strip()]
        if date_to.strip():
            df = df[df["Date"].astype(str) <= date_to.strip()]

    payload = df.to_csv(index=False).encode("utf-8-sig")
    fname = f"attendance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return Response(
        content=payload,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
