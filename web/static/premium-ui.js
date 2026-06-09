/**
 * Premium UI: theme, sidebar, toasts, camera modal, face-scan overlay, animated stats.
 */
(function () {
  const THEME_KEY = "fas-premium-theme";

  function getTheme() {
    return localStorage.getItem(THEME_KEY) || "dark";
  }

  function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
    const icon = document.getElementById("theme-toggle-icon");
    if (icon) icon.textContent = theme === "dark" ? "☀️" : "🌙";
  }

  function initTheme() {
    setTheme(getTheme());
    const btn = document.getElementById("theme-toggle");
    if (btn) {
      btn.addEventListener("click", () => {
        setTheme(getTheme() === "dark" ? "light" : "dark");
      });
    }
  }

  function initSidebar() {
    const sidebar = document.getElementById("premium-sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    const toggle = document.getElementById("sidebar-toggle");
    if (!sidebar || !toggle) return;

    const open = () => {
      sidebar.classList.add("open");
      backdrop?.classList.add("show");
    };
    const close = () => {
      sidebar.classList.remove("open");
      backdrop?.classList.remove("show");
    };

    toggle.addEventListener("click", () => {
      sidebar.classList.contains("open") ? close() : open();
    });
    backdrop?.addEventListener("click", close);
    sidebar.querySelectorAll("a").forEach((a) => a.addEventListener("click", () => {
      if (window.innerWidth < 992) close();
    }));
  }

  function showToast(message, type = "info", duration = 4000) {
    const root = document.getElementById("toast-root");
    if (!root) return;
    const el = document.createElement("div");
    el.className = `premium-toast ${type}`;
    el.textContent = message;
    root.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateX(100%)";
      el.style.transition = "0.3s ease";
      setTimeout(() => el.remove(), 300);
    }, duration);
  }

  function initFlashToasts() {
    const flash = document.querySelector("[data-flash-msg]");
    if (flash && flash.textContent.trim()) {
      const ok = flash.dataset.flashOk === "1";
      showToast(flash.textContent.trim(), ok ? "success" : "error");
    }
  }

  function animateStatNumbers() {
    document.querySelectorAll("[data-count-to]").forEach((el) => {
      const target = parseInt(el.dataset.countTo || "0", 10);
      const duration = 800;
      const start = performance.now();
      const tick = (now) => {
        const p = Math.min(1, (now - start) / duration);
        el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
  }

  function initFaceScanOverlay() {
    const shell = document.querySelector(".camera-shell");
    if (!shell) return;
    let overlay = shell.querySelector(".face-scan-overlay");
    if (!overlay) {
      overlay = document.createElement("div");
      overlay.className = "face-scan-overlay";
      overlay.innerHTML = `
        <div class="corner-frame"></div>
        <div class="scan-line"></div>
        <div class="confidence-pill" id="confidence-pill">AI Confidence: —</div>`;
      shell.appendChild(overlay);
    }
    window.PremiumUI = window.PremiumUI || {};
    window.PremiumUI.setScanning = (on, confidence) => {
      overlay.classList.toggle("active", !!on);
      const pill = document.getElementById("confidence-pill");
      if (pill && confidence != null) {
        pill.textContent = `AI Confidence: ${(confidence * 100).toFixed(1)}%`;
        pill.classList.toggle("show", on);
      }
    };
  }

  function initCameraModal() {
    const modal = document.getElementById("camera-modal");
    if (!modal) return;

    window.PremiumUI = window.PremiumUI || {};
    window.PremiumUI.openCameraModal = () => {
      modal.classList.add("open");
      document.body.style.overflow = "hidden";
      const shell = modal.querySelector(".camera-shell");
      const inlineShell = document.querySelector("#overview-section .camera-shell, #mark-attendance-section .camera-shell");
      const video = document.getElementById("video");
      if (shell && inlineShell && video && !shell.contains(video)) {
        shell.appendChild(video);
      }
      if (typeof startCamera === "function") startCamera();
      shell?.querySelector(".face-scan-overlay")?.classList.add("active");
    };
    window.PremiumUI.closeCameraModal = () => {
      modal.classList.remove("open");
      document.body.style.overflow = "";
      const inlineHost = document.getElementById("inline-video-host");
      const video = document.getElementById("video");
      if (inlineHost && video) inlineHost.appendChild(video);
    };

    modal.querySelector("[data-close-modal]")?.addEventListener("click", () => {
      window.PremiumUI.closeCameraModal();
    });
  }

  function wrapMarkAttendance() {
    const markBtn = document.getElementById("mark-btn");
    if (!markBtn || !document.getElementById("camera-modal")) return;

    markBtn.addEventListener("click", async (e) => {
      if (markBtn.disabled) return;
      const orig = window.markAttendance;
      if (typeof orig !== "function") return;

      window.PremiumUI?.setScanning?.(true);
      try {
        await orig();
      } finally {
        setTimeout(() => window.PremiumUI?.setScanning?.(false), 600);
      }
    });
  }

  function initStudentFab() {
    const fab = document.getElementById("student-fab");
    const markSection = document.getElementById("overview-section");
    if (!fab || !markSection) return;
    fab.classList.add("visible");
    fab.addEventListener("click", () => {
      markSection.scrollIntoView({ behavior: "smooth" });
      window.PremiumUI?.openCameraModal?.();
    });
  }

  function initNavHighlight() {
    const sections = document.querySelectorAll("[data-section-id]");
    const links = document.querySelectorAll(".premium-nav a[data-section]");
    if (!sections.length || !links.length) return;

    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const id = entry.target.dataset.sectionId;
            links.forEach((l) => l.classList.toggle("active", l.dataset.section === id));
          }
        });
      },
      { rootMargin: "-40% 0px -50% 0px" }
    );
    sections.forEach((s) => obs.observe(s));
  }

  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initSidebar();
    initFlashToasts();
    animateStatNumbers();
    initFaceScanOverlay();
    initCameraModal();
    initStudentFab();
    initNavHighlight();

    window.PremiumUI = window.PremiumUI || {};
    window.PremiumUI.toast = showToast;
  });
})();
