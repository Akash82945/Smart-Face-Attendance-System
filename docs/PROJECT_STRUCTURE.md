# Project Structure

Production layout after cleanup (only required files and folders).

```
Face_Attendance_System/
├── config.py                 # Paths, thresholds, security flags
├── main.py                   # Optional terminal CLI (web app is primary)
├── requirements.txt
├── setup.bat                 # → scripts/bootstrap_environment.bat
├── run_web.bat               # → scripts/start_web_server.bat
├── backup_my_data.bat        # Backup data/ and SSL certs
├── README.md
│
├── web/                      # Web UI + FastAPI routes
│   ├── app.py
│   ├── templates/            # login, dashboards, admin pages
│   └── static/               # premium.css, app.js, premium-ui.js, style.css
│
├── src/
│   ├── ui/app.py             # Uvicorn entry: src.ui.app:app
│   ├── api/face_routes.py    # /api/register-face, generate-embedding, etc.
│   └── services/             # auth, attendance, FaceNet, embeddings, security
│
├── scripts/
│   ├── bootstrap_environment.bat   # Create .venv + pip install
│   ├── start_web_server.bat          # HTTP server (modes 1/2/3)
│   ├── start_web_server_https.bat    # HTTPS server (camera on Wi-Fi)
│   ├── generate_embeddings.py        # CLI: build embedding gallery
│   └── realtime_recognition.py       # Optional webcam CLI attendance
│
├── data/                     # Runtime data (not in git for large folders)
│   ├── users.json
│   ├── Dataset/              # Face sample images
│   ├── embeddings/           # JSON gallery (primary)
│   ├── Attendance/           # Attendance_Log.csv
│   ├── Profile_Photos/
│   ├── User_Backup/
│   └── Trained_Model/        # embeddings.sqlite3 mirror
│
└── docs/
    ├── PROJECT_STRUCTURE.md  # This file
    ├── report markdown.md    # Project report for Word
    └── screenshots/          # Report figures (PNG/JPG)
```

## Removed (not needed)

| Item | Reason |
|------|--------|
| `core/` | Legacy CLI shims; logic moved to `src/services/` |
| `utils/` | Empty folder |
| `src/cli/` | Empty package |
| `scripts/setup.bat` | Duplicate of root `setup.bat` |
| `docs/CLEANUP_REPORT.md` | Old one-time cleanup log |

## Workflow

1. `setup.bat` once — creates `.venv` and installs dependencies.
2. `run_web.bat` — start server (`http://127.0.0.1:8000` or network HTTPS).
3. Admin: register students → students capture samples → **Sync Database**.
4. Teacher: open attendance session → students mark via face scan.
5. Gallery: `data/embeddings/*.json`.

## Recognition stack

- **Detection:** MTCNN (`detection_service.py`)
- **Embeddings:** FaceNet (`facenet_service.py`)
- **Matching:** Cosine similarity (`recognition_service.py`)
- **Security:** Liveness + anti-spoof (`security_service.py`, optional in `config.py`)
