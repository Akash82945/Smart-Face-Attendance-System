async function postForm(url, formData) {
  const res = await fetch(url, { method: "POST", body: formData });
  return await res.json();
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
  const card = document.getElementById("data-collection-card");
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
  setText("student-roll", profile.roll_no || "");
  const img = document.getElementById("profile-photo");
  if (img && profile.photo_url) img.src = profile.photo_url;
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
  if (img && data.photo_url) img.src = data.photo_url;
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
  const pass = document.getElementById("reg-pass")?.value || "";
  const form = new FormData();
  form.append("roll_no", roll);
  form.append("name", name);
  form.append("password", pass);
  const data = await postForm("/api/students/register", form);
  const msg = document.getElementById("reg-msg");
  if (msg) msg.textContent = data.message || "Done";
}

async function loadTodaySummary() {
  const res = await fetch("/api/attendance/today-summary");
  const data = await res.json();
  const target = document.getElementById("today-summary");
  renderKeyValueTable(target, {
    total_students: data.total_students ?? 0,
    present_confirmed: data.present_confirmed ?? 0,
    pending: data.pending ?? 0,
    absent: data.absent ?? 0,
  });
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

function renderStatusList(targetId, rows, actionType, subject) {
  const target = document.getElementById(targetId);
  if (!target) return;
  if (!rows || rows.length === 0) {
    target.innerHTML = `<div class="empty-state">No students in this list.</div>`;
    return;
  }
  const actionLabel =
    actionType === "confirm" ? "Confirm" : actionType === "absent" ? "Mark Absent" : "Mark Present";
  const actionValue = actionType === "confirm" ? "Confirmed" : actionType === "absent" ? "Absent" : "Confirmed";
  const tableRows = rows
    .map(
      (s) => `<tr>
        <td>${s.roll_no || ""}</td>
        <td>${s.name || ""}</td>
        <td><span class="status-badge status-${(s.status || "").toLowerCase()}">${s.status || ""}</span></td>
        <td><button class="small-btn" onclick="updateStudentStatus('${s.roll_no}', '${actionValue}', '${subject || ""}')">${actionLabel}</button></td>
      </tr>`
    )
    .join("");
  target.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Roll No</th><th>Name</th><th>Status</th><th>Action</th></tr></thead><tbody>${tableRows}</tbody></table></div>`;
}

async function loadTodayStudentStatus() {
  const subject = document.getElementById("status-subject")?.value || "";
  const query = subject ? `?subject=${encodeURIComponent(subject)}` : "";
  const res = await fetch(`/api/attendance/today-students${query}`);
  const data = await res.json();
  const msg = document.getElementById("status-msg");
  if (!data.ok) {
    if (msg) msg.textContent = data.message || "Failed to load status.";
    return;
  }

  const rows = data.students || [];
  const pending = rows.filter((r) => r.status === "Pending");
  const present = rows.filter((r) => r.status === "Present");
  const absent = rows.filter((r) => r.status === "Absent");

  renderStatusList("pending-list", pending, "confirm", subject);
  renderStatusList("present-list", present, "absent", subject);
  renderStatusList("absent-list", absent, "present", subject);

  if (msg) msg.textContent = `Loaded ${rows.length} students for ${subject || "all subjects"} (${data.today}).`;
}

async function updateStudentStatus(rollNo, status, subject) {
  const form = new FormData();
  form.append("roll_no", rollNo);
  form.append("status", status);
  form.append("subject", subject || "");
  const data = await postForm("/api/attendance/manual-status", form);
  const msg = document.getElementById("status-msg");
  if (msg) msg.textContent = data.message || "Updated.";
  await loadTodayStudentStatus();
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

async function markAttendance() {
  const imageData = captureDataUrl({ width: 640, height: 480, quality: 0.85 });
  const msg = document.getElementById("mark-msg");
  if (!imageData) {
    if (msg) msg.textContent = "Please start camera first and wait 1-2 seconds.";
    return;
  }
  const form = new FormData();
  form.append("image_data", imageData);
  const data = await postForm("/api/attendance/mark", form);
  if (msg) msg.textContent = data.message || JSON.stringify(data);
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
  const res = await fetch("/api/attendance/session");
  const data = await res.json();
  const session = data.session || {};

  const teacherInfo = document.getElementById("session-info");
  renderKeyValueTable(teacherInfo, session);

  const status = document.getElementById("session-status");
  const markBtn = document.getElementById("mark-btn");
  if (status) {
    if (session.active) {
      status.textContent = `Attendance open for subject: ${session.subject}`;
    } else {
      status.textContent = "Attendance closed. Wait for teacher permission.";
    }
  }
  if (markBtn) markBtn.disabled = !session.active;
}

async function startAttendanceSession() {
  const subject = document.getElementById("session-subject")?.value || "";
  const msg = document.getElementById("session-msg");
  const form = new FormData();
  form.append("subject", subject);
  const data = await postForm("/api/attendance/session/start", form);
  if (msg) msg.textContent = data.message || "Done";
  await loadAttendanceSession();
}

async function stopAttendanceSession() {
  const msg = document.getElementById("session-msg");
  const data = await postForm("/api/attendance/session/stop", new FormData());
  if (msg) msg.textContent = data.message || "Done";
  await loadAttendanceSession();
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

  // Student Dashboard specific init
  const isStudentPage = !!document.getElementById("mark-btn");
  if (isStudentPage) {
    // 1. Load attendance session first (enables/disables mark button)
    safeInit("Attendance Session", loadAttendanceSession);
    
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
  const isAdminPage = !!document.getElementById("students-list");
  if (isAdminPage) {
    safeInit("Student List", loadStudents);
    safeInit("Today Summary", loadTodaySummary);
    safeInit("Attendance Session", loadAttendanceSession);
  }
});
