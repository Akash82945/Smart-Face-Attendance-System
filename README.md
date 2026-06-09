# VisionRoll Next Generation

**Smart Attendance System Using Face Recognition**

AI-powered face attendance web application for Khalsa College of Engineering and Technology (KCET). Built with FaceNet + MTCNN, FastAPI, and a premium admin/student portal.

## Overview

This project provides:
- Teacher and student login
- Face-sample collection and model training
- Face-based attendance marking
- Teacher approval workflow for attendance
- Student and teacher dashboards

## Requirements

- Python 3.8+
- Windows (batch scripts included)
- Webcam access
- Internet (only for first-time package installation)

## Quick Start (Recommended)

1. Double-click `setup.bat` (first time only).
2. Double-click `run_web.bat`.
3. Choose one mode:
   - `1` Local laptop only (`http://127.0.0.1:8000`) 
   - `2` Same Wi-Fi over HTTP (`http://<HOST_IP>:8000`)
   - `3` Same Wi-Fi over HTTPS (`https://<HOST_IP>:8443`, "https://192.168.0.248:8443") - best for camera on other devices

## Manual Setup

Create and activate virtual environment:

```bash
python -m venv .venv
```

PowerShell:

```bash
.venv\Scripts\Activate.ps1
```

CMD:

```bash
.venv\Scripts\activate.bat
```

Install dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run Options

### Option A: Local run (single laptop)

```bash
python -m uvicorn src.ui.app:app --host 127.0.0.1 --port 8000 --reload
```

Open: [http://127.0.0.1:8000](http://127.0.0.1:8000)

### Option B: Same Wi-Fi over HTTP

```bash
python -m uvicorn src.ui.app:app --host 0.0.0.0 --port 8000 --reload
```

Find host IP:

```bash
ipconfig
```

Open from other devices:

- `http://<HOST_IP>:8000`

### Option C: Same Wi-Fi over HTTPS (camera-friendly)

```bash
scripts\start_web_server_https.bat
```

Open:
- Same laptop: `https://localhost:8443`
- Other devices: `https://<HOST_IP>:8443`

Notes:
- Browser may show a certificate warning the first time. Continue to the site.
- HTTPS is required in many browsers for camera access on non-localhost URLs.

## Default Flow

1. Login as teacher/admin.
2. Register students.
3. Student logs in and captures face samples.
4. Teacher trains the model.
5. Teacher enables attendance session.
6. Student marks attendance.
7. Teacher confirms attendance.

## Important Notes

- Camera access requires browser permission.
- If camera does not open on network IP with HTTP, use HTTPS mode (option `3`) or localhost.
- Face embeddings (JSON gallery): `data/embeddings/<student_id>.json`
- Legacy SQLite mirror: `data/Trained_Model/embeddings.sqlite3`

## Useful Scripts

- `setup.bat` - setup wrapper
- `run_web.bat` - run wrapper
- `scripts/bootstrap_environment.bat` - environment setup
- `scripts/start_web_server.bat` - main launcher (modes 1/2/3)
- `scripts/start_web_server_https.bat` - HTTPS launcher

## Screenshots

Add project screenshots in `docs/screenshots/` and reference them here.

Suggested screenshots:
- Login page
- Teacher dashboard
- Student dashboard
- Attendance summary table
- Data collection flow

Example markdown format:

```md
![Login](docs/screenshots/login.png)
![Teacher Dashboard](docs/screenshots/teacher_dashboard.png)
```

## Troubleshooting

### Camera not opening

- Allow camera permission in browser site settings.
- Close other apps using camera (Zoom, Meet, Camera app).
- Use latest Chrome or Edge.
- If using network IP (`http://192.168.x.x`), switch to HTTPS mode (`run_web.bat` -> option `3`).

### Camera blocked on HTTP IP

Modern browsers block camera on insecure contexts for non-localhost addresses.

Use one of these:
- `https://localhost:8443` (same laptop)
- `https://<HOST_IP>:8443` (other devices on same Wi-Fi, with certificate warning accepted)

### HTTPS certificate warning

- First run generates a development certificate.
- Browser warning is expected.
- Click **Advanced** and continue to the site.

### Student cannot mark attendance

- Teacher must enable attendance session first.
- Student should start camera before clicking **Mark Attendance**.
- Make sure face is clearly visible and lighting is good.

### Data collection is slow

- Use **Fast Capture x5** button in student dashboard.
- Keep face steady and centered.
- Ensure stable Wi-Fi if using another device.

### Login fails

- Check username and password carefully.
- For student password reset, use **Forgot Password** and correct student name.
- Confirm account role (teacher/student) matches selected login type.

### Server not reachable on Wi-Fi

- Confirm host and device are on same network.
- Run `ipconfig` on host and use correct IPv4 address.
- Allow Python through Windows Firewall (Private network).

### Face not detected or not recognized (Mark Attendance)

Recognition uses **MTCNN + FaceNet** (deep learning embeddings), not classical LBPH.

1. **Data collection**: Student must capture enough samples (default: 40).
2. **Build embeddings**: Teacher runs **Sync Database / Train Model** or `POST /api/generate-embedding`. Check `data/embeddings/` for JSON files.
3. **Dependencies**: `facenet-pytorch`, `torch`, `torchvision`, `opencv-contrib-python` (see `requirements.txt`).
4. **Same person**: The face on camera must match the logged-in student account.
5. **Lighting / position**: Face the camera, avoid backlight, only one face in frame.
6. **Still failing**: Recollect samples, rebuild embeddings. Tune `COSINE_SIMILARITY_THRESHOLD` in `config.py` (default `0.7`; higher = stricter).

### Anti-proxy: liveness & anti-spoof

In `config.py` set (then restart server and **Ctrl+F5** in the browser):

```python
ENFORCE_LIVENESS = True
ENFORCE_ANTISPOOF = True
```

Or before starting the server:

```bat
set ENFORCE_LIVENESS=1
set ENFORCE_ANTISPOOF=1
run_web.bat
```

- **Liveness**: Mark attendance captures **3 live frames** (~1.2s). A static phone photo usually fails.
- **Anti-spoof**: Texture/frequency check on the face crop; many screen/print attacks are blocked (not 100%).

Tune if too strict: lower `ANTISPOOF_MIN_SCORE` (default `0.30`) or `LIVENESS_MIN_FRAME_DIFF` in `config.py`.

### Face API (FastAPI)

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/register-face` | POST | Save aligned face sample to dataset |
| `/api/generate-embedding` | POST | Build gallery from dataset |
| `/api/recognize-face` | POST | Recognize face from image |
| `/api/mark-attendance` | POST | Recognize + write pending attendance |

## Project Structure

See `docs/PROJECT_STRUCTURE.md` for a full structure map.

## Optional CLI Mode

```bash
python main.py
```
