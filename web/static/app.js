async function postForm(url, formData) {
  const res = await fetch(url, { method: "POST", body: formData });
  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    const data = await res.json();
    if (!res.ok && data.ok === undefined) {
      return { ok: false, message: data.message || data.detail || `Request failed (${res.status}).` };
    }
    return data;
  }
  const text = await res.text();
  if (!res.ok) {
    return { ok: false, message: text || `Request failed (${res.status}).` };
  }
  return { ok: true, message: text || "Done." };
}

function setText(id, text) {
  const el = document.getElementById(id);
  if (el) el.textContent = text;
}

function initInteractiveCards() {
  const cards = document.querySelectorAll(".card[data-collapsible='true']");
  cards.forEach((card, index) => {
    const title = card.querySelector(":scope > .section-title");
    if (!title) return;

    card.classList.add("card-collapsible");
    const cardKey = card.id ? `card:${card.id}` : `card:auto:${index}:${title.textContent.trim()}`;
    const storageKey = `fas:${cardKey}:collapsed`;

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "section-title-toggle";
    toggle.innerHTML = `<span>${title.innerHTML}</span><span class="section-title-chevron">&#9662;</span>`;

    title.innerHTML = "";
    title.appendChild(toggle);

    const applyState = (collapsed) => {
      card.classList.toggle("card-collapsed", collapsed);
      localStorage.setItem(storageKey, collapsed ? "1" : "0");
    };

    const saved = localStorage.getItem(storageKey);
    if (saved === "1") applyState(true);

    toggle.addEventListener("click", () => {
      const collapsed = !card.classList.contains("card-collapsed");
      applyState(collapsed);
    });
  });
}

function renderTable(target, columns, rows) {
  if (!target) return;
  if (!rows || rows.length === 0) {
    target.innerHTML = `<div class="empty-state">No data available.</div>`;
    return;
  }
  const thead = columns.map((c) => `<th>${c.label}</th>`).join("");
  const tbody = rows
    .map((row) => {
      const cells = columns.map((c) => `<td>${row[c.key] ?? ""}</td>`).join("");
      return `<tr>${cells}</tr>`;
    })
    .join("");
  target.innerHTML = `<div class="table-wrap"><table><thead><tr>${thead}</tr></thead><tbody>${tbody}</tbody></table></div>`;
}

function renderKeyValueTable(target, data) {
  if (!target) return;
  const rows = Object.entries(data || {}).map(([key, value]) => ({
    field: key,
    value: typeof value === "object" ? JSON.stringify(value) : String(value),
  }));
  renderTable(
    target,
    [
      { key: "field", label: "Field" },
      { key: "value", label: "Value" },
    ],
    rows
  );
}

function setDataCollectionVisibility(readyForTraining, sampleCount, requiredSamples) {
  const card = document.getElementById("data-collection-card") || document.getElementById("profile-section");
  const profileMsg = document.getElementById("profile-msg");
  if (!card) return;
  if (readyForTraining) {
    card.style.display = "none";
    if (profileMsg) {
      profileMsg.textContent = `Face samples already complete (${sampleCount}/${requiredSamples}). Data collection hidden.`;
    }
    return;
  }
  card.style.display = "";
}

async function loadStudentProfile() {
  const res = await fetch("/api/student/profile");
  const data = await res.json();
  if (!data.ok) return;
  const profile = data.profile || {};
  setText("student-name", profile.name || "");
  setText("student-name-detail", profile.name || "");
  setText("student-roll", profile.roll_no || "");
  setText("student-roll-detail", profile.roll_no || "");
  setText("student-branch", profile.branch || "");
  setText("student-college", profile.college_name || "");
  const rollLabel = document.getElementById("student-roll");
  if (rollLabel && profile.roll_no && rollLabel.tagName === "P") {
    rollLabel.innerHTML = `Roll No: <strong>${escapeHtml(profile.roll_no)}</strong>`;
  }
  const img = document.getElementById("profile-photo");
  const heroImg = document.getElementById("profile-hero-photo");
  const thumb = document.getElementById("sidebar-profile-thumb");
  const photoUrl = profile.photo_url || "/static/placeholder.svg";
  if (img) img.src = photoUrl;
  if (heroImg) heroImg.src = photoUrl;
  if (thumb && profile.photo_url) thumb.src = profile.photo_url;
  setDataCollectionVisibility(profile.ready_for_training, profile.sample_count || 0, profile.required_samples || 40);
}

async function uploadProfilePhoto() {
  const input = document.getElementById("profile-photo-input");
  const msg = document.getElementById("profile-msg");
  const file = input?.files?.[0];
  if (!file) {
    if (msg) msg.textContent = "Please select an image file first.";
    return;
  }
  const form = new FormData();
  form.append("image_file", file);
  const data = await postForm("/api/student/profile-photo", form);
  if (!data.ok) {
    if (msg) msg.textContent = data.message || "Photo upload failed.";
    return;
  }
  if (msg) msg.textContent = data.message || "Photo updated.";
  const img = document.getElementById("profile-photo");
  const heroImg = document.getElementById("profile-hero-photo");
  const thumb = document.getElementById("sidebar-profile-thumb");
  if (data.photo_url) {
    if (img) img.src = data.photo_url;
    if (heroImg) heroImg.src = data.photo_url;
    if (thumb) thumb.src = data.photo_url;
  }
}

async function loadStudents() {
  const res = await fetch("/api/students");
  const data = await res.json();
  const target = document.getElementById("students-list");
  if (!target) return;
  const students = data.students || [];
  if (!students.length) {
    target.innerHTML = `<div class="empty-state">No students available.</div>`;
    return;
  }
  const rows = students
    .map((s) => {
      const photo = s.photo_url
        ? `<img class="avatar-small" src="${s.photo_url}" alt="Photo of ${s.name || s.roll_no}" />`
        : `<div class="avatar-small avatar-placeholder">N/A</div>`;
      return `<tr><td>${photo}</td><td>${s.roll_no || ""}</td><td>${s.name || ""}</td></tr>`;
    })
    .join("");
  target.innerHTML =
    `<div class="table-wrap"><table><thead><tr><th>Photo</th><th>Roll No</th><th>Name</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

async function registerStudent() {
  const roll = document.getElementById("reg-roll")?.value || "";
  const name = document.getElementById("reg-name")?.value || "";
  const branch = document.getElementById("reg-branch")?.value || "";
  const pass = document.getElementById("reg-pass")?.value || "";
  const form = new FormData();
  form.append("roll_no", roll);
  form.append("name", name);
  form.append("branch", branch);
  form.append("password", pass);
  const data = await postForm("/api/students/register", form);
  const msg = document.getElementById("reg-msg");
  if (msg) msg.textContent = data.message || "Done";
}

function updateDashboardStat(key, value) {
  const el = document.querySelector(`[data-stat="${key}"]`);
  if (!el) return;
  const n = Number(value) || 0;
  el.dataset.countTo = String(n);
  el.textContent = String(n);
}

async function loadTodaySummary(showToast = false) {
  const res = await fetch("/api/attendance/today-summary");
  const data = await res.json();
  if (!data.ok && data.message) {
    if (showToast) window.PremiumUI?.toast?.(data.message, "error");
    return;
  }
  updateDashboardStat("total_students", data.total_students ?? 0);
  updateDashboardStat("present_confirmed", data.present_confirmed ?? 0);
  updateDashboardStat("pending", data.pending ?? 0);
  updateDashboardStat("absent", data.absent ?? 0);
  if (showToast) window.PremiumUI?.toast?.("Dashboard stats updated", "success");
}

async function confirmAttendance() {
  const roll = document.getElementById("confirm-roll")?.value || "";
  const subject = document.getElementById("confirm-subject")?.value || "";
  const form = new FormData();
  form.append("roll_no", roll);
  form.append("subject", subject);
  const data = await postForm("/api/attendance/confirm", form);
  const msg = document.getElementById("confirm-msg");
  if (msg) msg.textContent = data.message || "Done";
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderStatusList(targetId, rows, actionType, subject) {
  const target = document.getElementById(targetId);
  if (!target) return;
  if (!rows || rows.length === 0) {
    target.innerHTML = `<div class="empty-state">No students in this list.</div>`;
    return;
  }
  const actionLabel =
    actionType === "confirm" ? "Confirm" : actionType === "absent" ? "Mark absent" : "Mark present";
  const actionValue = actionType === "confirm" ? "Confirmed" : actionType === "absent" ? "Absent" : "Confirmed";
  const statusClass = (status) => {
    const s = String(status || "").toLowerCase();
    if (s === "pending") return "pending";
    if (s === "present" || s === "confirmed") return "present";
    if (s === "absent") return "absent";
    return "pending";
  };
  const actionBtnClass =
    actionType === "confirm"
      ? "board-action-btn confirm"
      : actionType === "absent"
        ? "board-action-btn absent-action"
        : "board-action-btn";
  const listRows = rows
    .map((s) => {
      const roll = escapeHtml(s.roll_no || "");
      const name = escapeHtml(s.name || "—");
      const st = escapeHtml(s.status || "");
      const rollAttr = String(s.roll_no || "").replace(/"/g, "&quot;");
      return `<div class="attendance-student-item">
        <div class="attendance-student-main">
          <span class="student-roll">${roll}</span>
          <span class="student-name">${name}</span>
        </div>
        <span class="status-badge status-${statusClass(s.status)}">${st}</span>
        <button type="button" class="${actionBtnClass}" data-roll="${rollAttr}" data-status="${actionValue}" data-subject="${escapeHtml(subject || "")}">${actionLabel}</button>
      </div>`;
    })
    .join("");
  target.innerHTML = `<div class="attendance-student-list">
    <div class="attendance-student-list-head">
      <span>Roll No</span><span>Name</span><span>Status</span><span>Action</span>
    </div>
    ${listRows}
  </div>`;
  target.querySelectorAll("button[data-roll]").forEach((btn) => {
    btn.addEventListener("click", () => {
      updateStudentStatus(btn.dataset.roll, btn.dataset.status, btn.dataset.subject);
    });
  });
}

let adminStatusTimer = null;

function stopAdminStatusPolling() {
  if (adminStatusTimer) {
    clearInterval(adminStatusTimer);
    adminStatusTimer = null;
  }
}

function startAdminStatusPolling() {
  stopAdminStatusPolling();
  const board = document.getElementById("pending-list");
  if (!board) return;
  loadTodayStudentStatus(false);
  adminStatusTimer = setInterval(() => loadTodayStudentStatus(false), 8000);
}

async function loadTodayStudentStatus(showToastOnManual = true) {
  const subject = document.getElementById("status-subject")?.value || "";
  const query = subject ? `?subject=${encodeURIComponent(subject)}` : "";
  const liveHint = document.getElementById("status-live-hint");
  const msg = document.getElementById("status-msg");
  try {
    const res = await fetch(`/api/attendance/today-students${query}`);
    const data = await res.json();
    if (!data.ok) {
      if (msg) msg.textContent = data.message || "Failed to load status.";
      if (liveHint) liveHint.textContent = "Update failed";
      return;
    }

    const rows = data.students || [];
    const pending = rows.filter((r) => r.status === "Pending");
    const present = rows.filter((r) => r.status === "Present");
    const absent = rows.filter((r) => r.status === "Absent");

    renderStatusList("pending-list", pending, "confirm", subject);
    renderStatusList("present-list", present, "absent", subject);
    renderStatusList("absent-list", absent, "present", subject);

    const setCount = (id, n) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(n);
    };
    setCount("pending-count", pending.length);
    setCount("present-count", present.length);
    setCount("absent-count", absent.length);

    const subjLabel = subject || "all subjects";
    const timeStr = new Date().toLocaleTimeString();
    if (msg) {
      msg.textContent = `${rows.length} students · ${subjLabel} · ${data.today || ""} · ${timeStr}`;
    }
    if (liveHint) {
      liveHint.textContent = `Live · ${timeStr}`;
      liveHint.classList.add("live");
    }
    if (showToastOnManual && typeof PremiumUI !== "undefined" && PremiumUI.toast) {
      PremiumUI.toast(`Loaded ${rows.length} students`, "success");
    }
  } catch (err) {
    if (msg) msg.textContent = "Could not refresh attendance board.";
    if (liveHint) {
      liveHint.textContent = "Connection error";
      liveHint.classList.remove("live");
    }
  }
}

async function updateStudentStatus(rollNo, status, subject) {
  const form = new FormData();
  form.append("roll_no", rollNo);
  form.append("status", status);
  form.append("subject", subject || "");
  const data = await postForm("/api/attendance/manual-status", form);
  const msg = document.getElementById("status-msg");
  if (msg) msg.textContent = data.message || "Updated.";
  await loadTodayStudentStatus(false);
}

async function startCamera() {
  const video = document.getElementById("video");
  if (!video) return;
  const msgEl = document.getElementById("mark-msg");
  const isLocalhost = location.hostname === "localhost" || location.hostname === "127.0.0.1";

  // Most browsers expose camera APIs only on secure contexts (HTTPS/localhost).
  if (!window.isSecureContext && !isLocalhost) {
    const localUrl = `${location.protocol}//localhost:${location.port || "8000"}${location.pathname}`;
    if (msgEl) {
      msgEl.innerHTML =
        `Camera blocked on HTTP IP address by browser security. ` +
        `Open on same laptop using <a href="${localUrl}" target="_self">localhost link</a>, ` +
        `or run app with HTTPS for other devices.`;
    }
    return false;
  }

  try {
    let stream = null;
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
      stream = await navigator.mediaDevices.getUserMedia({ video: true });
    } else if (navigator.getUserMedia) {
      stream = await new Promise((resolve, reject) =>
        navigator.getUserMedia({ video: true }, resolve, reject)
      );
    } else {
      setText("mark-msg", "Camera API is not available in this browser. Use latest Chrome or Edge.");
      return;
    }

    video.srcObject = stream;
    video.muted = true;
    await video.play();
    setText("mark-msg", "Camera started successfully.");
  } catch (err) {
    const errName = (err && err.name) || "";
    if (errName === "NotAllowedError") {
      setText("mark-msg", "Camera permission denied. Allow camera access in browser site settings, then retry.");
      return;
    }
    if (errName === "NotFoundError") {
      setText("mark-msg", "No camera device found. Connect a camera and retry.");
      return;
    }
    if (errName === "NotReadableError") {
      setText("mark-msg", "Camera is busy in another app (Zoom/Meet/Camera). Close that app and retry.");
      return;
    }
    setText("mark-msg", "Camera not opened. Allow camera permission and use latest Chrome/Edge.");
  }
}

function captureDataUrl(options = {}) {
  const targetWidth = options.width || 640;
  const targetHeight = options.height || 480;
  const quality = options.quality ?? 0.9;
  const video = document.getElementById("video");
  const canvas = document.getElementById("canvas");
  if (!video || !canvas) return null;
  if (!video.videoWidth || !video.videoHeight) return null;
  const ctx = canvas.getContext("2d");
  canvas.width = targetWidth;
  canvas.height = targetHeight;
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL("image/jpeg", quality);
}

async function captureLivenessBurst(count = 3, delayMs = 400) {
  const frames = [];
  for (let i = 0; i < count; i++) {
    const url = captureDataUrl({ width: 640, height: 480, quality: 0.85 });
    if (!url) return null;
    frames.push(url);
    if (i < count - 1) {
      await new Promise((resolve) => setTimeout(resolve, delayMs));
    }
  }
  return frames;
}

async function markAttendance() {
  const msg = document.getElementById("mark-msg");
  const resultBox = document.getElementById("mark-result-box");
  const resultIcon = document.getElementById("mark-result-icon");
  const resultText = document.getElementById("mark-result-text");
  const resultDetail = document.getElementById("mark-result-detail");
  const markBtn = document.getElementById("mark-btn");

  if (markBtn) {
    markBtn.disabled = true;
    markBtn.textContent = "⏳ Liveness scan…";
  }
  if (msg) msg.textContent = "Look at the camera — move your head slightly…";
  if (resultBox) resultBox.style.display = "none";

  const burst = await captureLivenessBurst(3, 400);
  if (!burst || burst.length < 3) {
    if (msg) msg.textContent = "Please start camera first and wait 1–2 seconds.";
    if (markBtn) {
      markBtn.disabled = false;
      markBtn.textContent = "Mark Attendance";
    }
    return;
  }

  if (markBtn) markBtn.textContent = "⏳ Verifying face…";

  const form = new FormData();
  form.append("image_data", burst[0]);
  form.append("image_data_2", burst[1]);
  form.append("image_data_3", burst[2]);

  try {
    const data = await postForm("/api/attendance/mark", form);

    if (data.ok) {
      window.PremiumUI?.toast?.(data.message || "Attendance marked!", "success");
      if (typeof window.PremiumUI?.closeCameraModal === "function") {
        setTimeout(() => window.PremiumUI.closeCameraModal(), 1200);
      }
      // SUCCESS
      if (resultBox) {
        resultBox.style.display = "block";
        resultBox.style.background = "linear-gradient(135deg, rgba(16,185,129,0.12) 0%, rgba(16,185,129,0.04) 100%)";
        resultBox.style.border = "2px solid rgba(16,185,129,0.3)";
      }
      if (resultIcon) resultIcon.textContent = "✅";
      if (resultText) {
        resultText.textContent = "Attendance Marked Successfully!";
        resultText.style.color = "#059669";
      }
      if (resultDetail) {
        const conf = data.confidence ? ` (Confidence: ${(data.confidence * 100).toFixed(1)}%)` : "";
        resultDetail.textContent = `${data.name || ""}${conf} — ${data.message || ""}`;
      }
      // Refresh today's status card
      if (typeof loadTodayStatus === "function") {
        await loadTodayStatus();
      }
    } else {
      window.PremiumUI?.toast?.(data.message || "Recognition failed", "error");
      // FAILED
      if (resultBox) {
        resultBox.style.display = "block";
        resultBox.style.background = "linear-gradient(135deg, rgba(239,68,68,0.12) 0%, rgba(239,68,68,0.04) 100%)";
        resultBox.style.border = "2px solid rgba(239,68,68,0.3)";
      }
      if (resultIcon) resultIcon.textContent = "❌";
      if (resultText) {
        resultText.textContent = "Attendance Not Marked";
        resultText.style.color = "#dc2626";
      }
      if (resultDetail) resultDetail.textContent = data.message || "Unknown error occurred.";
    }
  } catch (err) {
    if (resultBox) {
      resultBox.style.display = "block";
      resultBox.style.background = "linear-gradient(135deg, rgba(239,68,68,0.12) 0%, rgba(239,68,68,0.04) 100%)";
      resultBox.style.border = "2px solid rgba(239,68,68,0.3)";
    }
    if (resultIcon) resultIcon.textContent = "⚠️";
    if (resultText) {
      resultText.textContent = "Connection Error";
      resultText.style.color = "#dc2626";
    }
    if (resultDetail) resultDetail.textContent = "Failed to reach server. Check your connection.";
    console.error("markAttendance error:", err);
  } finally {
    // Re-enable button
    if (markBtn) {
      markBtn.textContent = "Mark Now";
      // Re-check if session is still active
      try {
        const sessionRes = await fetch("/api/attendance/session");
        const sessionData = await sessionRes.json();
        markBtn.disabled = !sessionData.session?.active;
      } catch (_) {
        markBtn.disabled = false;
      }
    }
  }
}

async function loadTodayStatus() {
  const statusBox = document.getElementById("today-status-box");
  const statusIcon = document.getElementById("today-status-icon");
  const statusLabel = document.getElementById("today-status-label");
  const statusDetail = document.getElementById("today-status-detail");
  const statusTime = document.getElementById("today-status-time-text");
  const recordsDiv = document.getElementById("today-status-records");
  if (!statusBox) return;

  try {
    const res = await fetch("/api/attendance/my-today-status");
    const data = await res.json();
    if (!data.ok) return;

    if (!data.marked) {
      // NOT MARKED
      statusBox.style.background = "linear-gradient(135deg, rgba(239,68,68,0.08) 0%, rgba(239,68,68,0.02) 100%)";
      statusBox.style.border = "2px solid rgba(239,68,68,0.15)";
      if (statusIcon) statusIcon.textContent = "❌";
      if (statusLabel) {
        statusLabel.textContent = "Not Marked";
        statusLabel.className = "fw-black text-danger";
        statusLabel.style.fontSize = "1.1rem";
      }
      if (statusDetail) statusDetail.textContent = "Attendance has not been marked yet today";
      if (statusTime) statusTime.textContent = "";
      if (recordsDiv) recordsDiv.style.display = "none";
    } else if (data.status === "Pending") {
      // PENDING
      statusBox.style.background = "linear-gradient(135deg, rgba(245,158,11,0.10) 0%, rgba(245,158,11,0.03) 100%)";
      statusBox.style.border = "2px solid rgba(245,158,11,0.2)";
      if (statusIcon) statusIcon.textContent = "⏳";
      if (statusLabel) {
        statusLabel.textContent = "Pending Confirmation";
        statusLabel.className = "fw-black";
        statusLabel.style.fontSize = "1.1rem";
        statusLabel.style.color = "#d97706";
      }
      if (statusDetail) statusDetail.textContent = `Marked for ${data.subject || "class"} — waiting for teacher confirmation`;
      if (statusTime) statusTime.textContent = data.time ? `at ${data.time}` : "";
    } else {
      // PRESENT / CONFIRMED
      statusBox.style.background = "linear-gradient(135deg, rgba(16,185,129,0.10) 0%, rgba(16,185,129,0.03) 100%)";
      statusBox.style.border = "2px solid rgba(16,185,129,0.2)";
      if (statusIcon) statusIcon.textContent = "✅";
      if (statusLabel) {
        statusLabel.textContent = "Attendance Marked Successfully";
        statusLabel.className = "fw-black text-success";
        statusLabel.style.fontSize = "1.1rem";
      }
      if (statusDetail) statusDetail.textContent = `Present for ${data.subject || "class"} today`;
      if (statusTime) statusTime.textContent = data.time ? `at ${data.time}` : "";
    }

    // Show per-subject breakdown if multiple records
    if (data.records && data.records.length > 1 && recordsDiv) {
      recordsDiv.style.display = "block";
      const rows = data.records.map(r => {
        let badgeClass = "bg-secondary";
        let icon = "⬜";
        if (r.status === "Confirmed" || r.status === "Present") { badgeClass = "bg-success"; icon = "✅"; }
        else if (r.status === "Pending") { badgeClass = "bg-warning text-dark"; icon = "⏳"; }
        else if (r.status === "Absent") { badgeClass = "bg-danger"; icon = "❌"; }
        return `<div class="d-flex align-items-center justify-content-between p-2 mb-1 rounded-3 bg-white border border-light">
          <div class="d-flex align-items-center gap-2">
            <span>${icon}</span>
            <span class="fw-bold small">${r.subject || "General"}</span>
          </div>
          <div class="d-flex align-items-center gap-2">
            <span class="badge ${badgeClass} rounded-pill small">${r.status}</span>
            <span class="small text-muted">${r.time || ""}</span>
          </div>
        </div>`;
      }).join("");
      recordsDiv.innerHTML = `<div class="small fw-bold text-muted mb-2">Subject-wise Breakdown</div>${rows}`;
    } else if (recordsDiv) {
      recordsDiv.style.display = "none";
    }
  } catch (err) {
    console.error("loadTodayStatus error:", err);
  }
}


let dailyChartInstance = null;
let weeklyChartInstance = null;

function renderAttendanceChart(canvasId, labels, data, label, color) {
  if (typeof Chart === 'undefined') {
    console.error("Chart.js library not loaded yet!");
    return null;
  }
  const ctx = document.getElementById(canvasId);
  if (!ctx) {
    console.warn(`Canvas element ${canvasId} not found.`);
    return null;
  }
  
  try {
    const existingChart = Chart.getChart(canvasId);
    if (existingChart) existingChart.destroy();

    return new Chart(ctx, {
      type: 'bar',
      data: {
        labels: labels.length ? labels : ['No Data'],
        datasets: [{
          label: label,
          data: data.length ? data : [0],
          backgroundColor: color + '33',
          borderColor: color,
          borderWidth: 2,
          borderRadius: 8,
          barThickness: 20
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 1000, easing: 'easeOutQuart' },
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: 'rgba(0,0,0,0.8)',
            titleFont: { size: 14, weight: 'bold' },
            padding: 12
          }
        },
        scales: {
          y: {
            beginAtZero: true,
            grid: { color: 'rgba(0,0,0,0.05)' },
            ticks: { stepSize: 1, precision: 0 }
          },
          x: {
            grid: { display: false }
          }
        }
      }
    });
  } catch (err) {
    console.error(`Failed to render chart ${canvasId}:`, err);
  }
}

async function loadStudentSummary() {
  const res = await fetch("/api/attendance/student-summary");
  const data = await res.json();
  if (!data.ok) {
    console.error("API error for student summary");
    return;
  }

  const d1 = document.getElementById("daily-summary");
  const d2 = document.getElementById("weekly-summary");
  const d3 = document.getElementById("daily-subject");
  const d4 = document.getElementById("weekly-subject");

  // Daily Chart - If empty, show dummy data for visual feedback
  const dailyData = (data.daily && data.daily.length > 0) ? data.daily : [{Day: 'No History', present: 0}];
  renderAttendanceChart(
    'dailyChart', 
    dailyData.map(d => d.Day), 
    dailyData.map(d => d.present), 
    'Present Count', 
    '#6366f1'
  );
  if (d1) d1.textContent = data.daily?.length ? `Tracking ${data.daily.length} active days` : "No attendance marked yet";

  // Weekly Chart
  const weeklyData = (data.weekly && data.weekly.length > 0) ? data.weekly : [{Week: 'No History', present: 0}];
  renderAttendanceChart(
    'weeklyChart', 
    weeklyData.map(d => d.Week), 
    weeklyData.map(d => d.present), 
    'Present Count', 
    '#10b981'
  );
  if (d2) d2.textContent = data.weekly?.length ? `Tracking ${data.weekly.length} weeks` : "No weekly data available";

  // Tables for Subject-wise
  renderTable(
    d3,
    [
      { key: "Day", label: "Date" },
      { key: "Subject", label: "Subject" },
      { key: "Status", label: "Status" }
    ],
    data.daily_subject || []
  );
  renderTable(
    d4,
    [
      { key: "Week", label: "Week" },
      { key: "Subject", label: "Subject" },
      { key: "Status", label: "Status" }
    ],
    data.weekly_subject || []
  );
}

async function captureSample() {
  const msg = document.getElementById("sample-msg");
  const isLocalhost = location.hostname === "localhost" || location.hostname === "127.0.0.1";
  if (!window.isSecureContext && !isLocalhost) {
    const localUrl = `${location.protocol}//localhost:${location.port || "8000"}${location.pathname}`;
    if (msg) {
      msg.innerHTML =
        `Data collection blocked on HTTP IP address by browser security. ` +
        `Open this page on same laptop using <a href="${localUrl}" target="_self">localhost link</a>, ` +
        `then start camera and retry.`;
    }
    return;
  }

  const video = document.getElementById("video");
  if (!video || !video.srcObject) {
    if (msg) msg.textContent = "Please click Start Camera first, allow permission, then retry.";
    return false;
  }

  const imageData = captureDataUrl({ width: 320, height: 240, quality: 0.6 });
  if (!imageData) {
    if (msg) msg.textContent = "Camera started but frame not ready. Wait 1-2 seconds and retry.";
    return false;
  }
  const form = new FormData();
  form.append("image_data", imageData);
  const data = await postForm("/api/dataset/capture-sample", form);
  if (!msg) return true;
  if (!data.ok) {
    msg.textContent = data.message || "Sample capture failed.";
    return false;
  }
  msg.textContent = `${data.message} (${data.sample_count}/${data.required})`;
  if (data.ready_for_training) {
    setDataCollectionVisibility(true, data.sample_count || 0, data.required || 40);
  }
  return true;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function captureSampleFast() {
  const msg = document.getElementById("sample-msg");
  const loops = 5;
  let completed = 0;
  let latestCount = 0;
  let required = 40;

  for (let i = 0; i < loops; i += 1) {
    if (msg) msg.textContent = `Fast capture running... ${i + 1}/${loops}`;
    const ok = await captureSample();
    if (!ok) break;
    completed += 1;

    // pull latest text update from previous call through a light API read
    try {
      const profileRes = await fetch("/api/student/profile");
      const profileData = await profileRes.json();
      if (profileData?.ok && profileData.profile) {
        latestCount = profileData.profile.sample_count || latestCount;
        required = profileData.profile.required_samples || required;
        if (profileData.profile.ready_for_training) {
          setDataCollectionVisibility(true, latestCount, required);
          if (msg) msg.textContent = `Fast capture complete. Samples done (${latestCount}/${required}).`;
          return;
        }
      }
    } catch (_) {
      // keep fast flow best-effort even if this refresh call fails
    }

    await sleep(220);
  }

  if (msg) {
    msg.textContent = `Fast capture done: ${completed}/${loops} steps completed.` +
      (latestCount ? ` Current samples: ${latestCount}/${required}.` : "");
  }
}

async function trainModel() {
  const msg = document.getElementById("train-msg");
  const data = await postForm("/api/model/train", new FormData());
  if (msg) msg.textContent = data.message || "Done";
}

async function loadAttendanceSession() {
  try {
    const res = await fetch("/api/attendance/session");
    const data = await res.json();
    const session = data.session || {};

    const teacherInfo = document.getElementById("session-info");
    if (teacherInfo) {
      if (session.active) {
        teacherInfo.innerHTML = `<div class="small text-muted">Subject: <strong>${session.subject}</strong> | Opened by: <strong>${session.opened_by}</strong> | At: ${session.opened_at}</div>`;
      } else {
        teacherInfo.innerHTML = ``;
      }
    }

    const status = document.getElementById("session-status");
    const markBtn = document.getElementById("mark-btn");
    if (status) {
      if (session.active) {
        status.className = "premium-badge premium-badge-live";
        status.innerHTML = `● Active — <strong>${session.subject}</strong>`;
      } else {
        status.className = "premium-badge";
        status.style.background = "rgba(248,113,113,0.12)";
        status.style.color = "var(--p-danger)";
        status.innerHTML = `● Closed — Session not open`;
      }
    }
    if (markBtn) markBtn.disabled = !session.active;
    const scannerBtn = document.getElementById("open-scanner-btn");
    if (scannerBtn) scannerBtn.disabled = !session.active;
  } catch (err) {
    console.error("loadAttendanceSession error:", err);
  }
}

async function startAttendanceSession() {
  const subjectEl = document.getElementById("session-subject");
  const subject = subjectEl?.value?.trim() || "";
  const msg = document.getElementById("session-msg");

  if (!subject) {
    if (msg) {
      msg.textContent = "⚠️ Please enter a subject name first!";
      msg.style.color = "#dc3545";
    }
    if (subjectEl) {
      subjectEl.focus();
      subjectEl.style.borderColor = "#dc3545";
      setTimeout(() => { subjectEl.style.borderColor = ""; }, 2000);
    }
    return;
  }

  const form = new FormData();
  form.append("subject", subject);
  try {
    const data = await postForm("/api/attendance/session/start", form);
    if (msg) {
      msg.textContent = data.message || "Session started.";
      msg.style.color = data.ok ? "#198754" : "#dc3545";
    }
    await loadAttendanceSession();
    if (document.getElementById("pending-list")) await loadTodayStudentStatus(false);
  } catch (err) {
    if (msg) {
      msg.textContent = "❌ Failed to start session. Check server connection.";
      msg.style.color = "#dc3545";
    }
    console.error("startAttendanceSession error:", err);
  }
}

async function stopAttendanceSession() {
  const msg = document.getElementById("session-msg");
  try {
    const data = await postForm("/api/attendance/session/stop", new FormData());
    if (msg) {
      msg.textContent = data.message || "Session stopped.";
      msg.style.color = data.ok ? "#198754" : "#dc3545";
    }
    await loadAttendanceSession();
    if (document.getElementById("pending-list")) await loadTodayStudentStatus(false);
  } catch (err) {
    if (msg) {
      msg.textContent = "❌ Failed to stop session. Check server connection.";
      msg.style.color = "#dc3545";
    }
    console.error("stopAttendanceSession error:", err);
  }
}

window.loadStudents = loadStudents;
window.registerStudent = registerStudent;
window.loadTodaySummary = loadTodaySummary;
window.confirmAttendance = confirmAttendance;
window.loadTodayStudentStatus = loadTodayStudentStatus;
window.updateStudentStatus = updateStudentStatus;
window.startCamera = startCamera;
window.markAttendance = markAttendance;
window.loadStudentSummary = loadStudentSummary;
window.captureSample = captureSample;
window.captureSampleFast = captureSampleFast;
window.trainModel = trainModel;
window.startAttendanceSession = startAttendanceSession;
window.stopAttendanceSession = stopAttendanceSession;
window.loadAttendanceSession = loadAttendanceSession;
window.uploadProfilePhoto = uploadProfilePhoto;
window.loadStudentProfile = loadStudentProfile;
window.loadTodayStatus = loadTodayStatus;

// Safe Initialization
document.addEventListener("DOMContentLoaded", () => {
  console.log("Dashboard Initializing...");
  
  const safeInit = async (name, fn) => {
    try {
      console.log(`[INIT] ${name}...`);
      await fn();
      console.log(`[INIT] ${name} ✓`);
    } catch (e) {
      console.warn(`[INIT] ${name} failed:`, e.message);
    }
  };

  initInteractiveCards();

  if (document.querySelector(".student-profile-page")) {
    safeInit("Student Profile Page", loadStudentProfile);
  }

  // Student Dashboard specific init
  const isStudentPage = !!document.getElementById("mark-btn");
  if (isStudentPage) {
    // 1. Load attendance session first (enables/disables mark button)
    safeInit("Attendance Session", loadAttendanceSession);

    // 1.5. Load today's attendance status
    safeInit("Today Status", loadTodayStatus);
    
    // 2. Load profile photo
    safeInit("Student Profile", async () => {
      const res = await fetch("/api/student/profile");
      const data = await res.json();
      if (!data.ok) return;
      const profile = data.profile || {};
      const img = document.getElementById("profile-photo");
      if (img && profile.photo_url) {
        img.src = profile.photo_url;
      }
      // Update sample visibility
      setDataCollectionVisibility(
        profile.ready_for_training, 
        profile.sample_count || 0, 
        profile.required_samples || 40
      );
    });

    // 3. Load charts
    safeInit("Attendance Charts", loadStudentSummary);
    
    // 4. Auto-start camera (with slight delay for page to settle)
    setTimeout(() => {
      safeInit("Camera", async () => {
        await startCamera();
        // Enable mark button after camera starts (if session is active)
        const video = document.getElementById("video");
        if (video && video.srcObject) {
          const markBtn = document.getElementById("mark-btn");
          // Only enable if session allows it
          const sessionRes = await fetch("/api/attendance/session");
          const sessionData = await sessionRes.json();
          if (markBtn && sessionData.session?.active) {
            markBtn.disabled = false;
          }
        }
      });
    }, 500);
  }

  // Admin/Teacher Dashboard init
  const isAdminPage = !!document.getElementById("students-list") || !!document.getElementById("admin-page-marker") || !!document.getElementById("session-subject");
  if (isAdminPage) {
    if (document.getElementById("students-list")) {
      safeInit("Student List", loadStudents);
    }
    safeInit("Today Summary", loadTodaySummary);
    safeInit("Attendance Session", loadAttendanceSession);
    safeInit("Live Attendance Board", startAdminStatusPolling);
    const statusSubject = document.getElementById("status-subject");
    if (statusSubject) {
      statusSubject.addEventListener("change", () => loadTodayStudentStatus(false));
      statusSubject.addEventListener("input", () => {
        clearTimeout(statusSubject._debounce);
        statusSubject._debounce = setTimeout(() => loadTodayStudentStatus(false), 400);
      });
    }
  }
});
