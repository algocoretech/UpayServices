import { api } from "../services/api.js";
import { escapeHtml } from "../components/ui.js";

const bannerContainer = document.getElementById("status-banner-container");
const heading = document.getElementById("verify-heading");
const subtitle = document.getElementById("verify-subtitle");
const maskedWrap = document.getElementById("masked-email-wrap");
const maskedText = document.getElementById("masked-email-text");
const pendingActions = document.getElementById("pending-actions");
const checkBtn = document.getElementById("btn-check-status");
const resendBtn = document.getElementById("btn-resend");
const timerDisplay = document.getElementById("countdown-timer");
const countdownWrap = document.getElementById("resend-countdown-wrap");

const params = new URLSearchParams(window.location.search);
const rawToken = params.get("token");

function setBanner(type, title, body) {
  const styles = {
    info: { bg: "bg-primary-fixed/50", icon: "mark_email_read", iconColor: "text-primary", text: "text-on-primary-fixed-variant" },
    success: { bg: "bg-secondary-fixed/40", icon: "check_circle", iconColor: "text-secondary", text: "text-on-secondary-container" },
    warning: { bg: "bg-tertiary-fixed/70", icon: "devices", iconColor: "text-tertiary-container", text: "text-tertiary" },
    error: { bg: "bg-error-container", icon: "error", iconColor: "text-error", text: "text-on-error-container" },
  };
  const s = styles[type] || styles.info;
  bannerContainer.innerHTML = `
    <div class="flex items-start space-x-3 ${s.bg} p-space-md rounded-lg">
      <span class="material-symbols-outlined ${s.iconColor} text-[22px] shrink-0">${s.icon}</span>
      <div>
        <p class="font-label-md text-label-md font-semibold ${s.text}">${escapeHtml(title)}</p>
        <p class="font-body-sm text-body-sm ${s.text} mt-0.5">${escapeHtml(body)}</p>
      </div>
    </div>
  `;
}

function startCooldown(seconds = 60) {
  let rem = seconds;
  resendBtn.disabled = true;
  countdownWrap.classList.remove("hidden");
  const update = () => {
    const mm = String(Math.floor(rem / 60)).padStart(2, "0");
    const ss = String(rem % 60).padStart(2, "0");
    timerDisplay.textContent = `${mm}:${ss}`;
  };
  update();
  const interval = setInterval(() => {
    rem -= 1;
    if (rem <= 0) {
      clearInterval(interval);
      resendBtn.disabled = false;
      countdownWrap.innerHTML = `<span>You can request a new verification link now.</span>`;
    } else {
      update();
    }
  }, 1000);
}

async function handleLinkArrival(token) {
  pendingActions.classList.add("hidden");
  heading.textContent = "Verifying Your Link...";
  subtitle.textContent = "Please wait while we validate your single-use device verification link.";
  setBanner("info", "Validating Token", "Checking verification token and browser session...");

  try {
    const resp = await api.post("/api/admin/auth/verify-link/", { token }, { skipAuthRedirect: true });
    if (resp.status === "authenticated" && resp.same_browser) {
      heading.textContent = "Device Verified";
      subtitle.textContent = "This browser has been registered as a trusted device for 7 days.";
      setBanner("success", "Verification Complete", "Redirecting to your Admin Dashboard...");
      setTimeout(() => {
        window.location.href = "dashboard.html";
      }, 900);
      return;
    }

    if (resp.status === "verified_other_browser") {
      heading.textContent = "Return to Original Browser";
      subtitle.textContent = "Your login was approved, but this link was opened in a different browser.";
      setBanner(
        "warning",
        "Opened in Another Browser",
        "For your security, only the browser where you started signing in can receive the authenticated session. Please return to your original browser and click 'I Have Verified — Continue to Dashboard' (or wait for it to redirect automatically)."
      );
      return;
    }

    setBanner("error", "Verification Failed", resp.message || "Unable to verify link.");
  } catch (err) {
    heading.textContent = "Verification Link Invalid";
    subtitle.textContent = "This verification link could not be used.";
    setBanner("error", "Verification Failed", err.message || "The verification link is invalid, expired, or already used.");
  }
}

async function checkPendingStatus() {
  try {
    const resp = await api.get("/api/admin/auth/verification-status/", { skipAuthRedirect: true });
    if (resp.masked_email) {
      maskedText.textContent = resp.masked_email;
      maskedWrap.classList.remove("hidden");
    }
    if (resp.status === "verified") {
      const done = await api.post("/api/admin/auth/complete-login/", {}, { skipAuthRedirect: true });
      if (done.status === "authenticated") {
        setBanner("success", "Device Verified", "Establishing trusted session and redirecting...");
        setTimeout(() => {
          window.location.href = "dashboard.html";
        }, 600);
        return true;
      }
    }
    if (resp.status === "expired") {
      setBanner("error", "Verification Link Expired", "The 10-minute verification window expired. Click Resend Verification Link or sign in again.");
      return true;
    }
  } catch (err) {
    if (err.status === 404 || err.status === 400) {
      setBanner("error", "No Pending Challenge", "No active login verification was found in this browser. Please sign in again.");
      return true;
    }
  }
  return false;
}

if (rawToken) {
  // Strip token from browser history immediately for safety
  window.history.replaceState({}, document.title, window.location.pathname);
  handleLinkArrival(rawToken);
} else {
  const cachedEmail = sessionStorage.getItem("upay_pending_email");
  if (cachedEmail) {
    maskedText.textContent = cachedEmail;
    maskedWrap.classList.remove("hidden");
  }
  setBanner("info", "Check Your Email", "Click the verification link sent to your inbox. Keep this browser tab open.");
  startCooldown(60);

  const pollTimer = setInterval(async () => {
    const stop = await checkPendingStatus();
    if (stop) clearInterval(pollTimer);
  }, 3000);

  checkBtn?.addEventListener("click", async () => {
    checkBtn.disabled = true;
    await checkPendingStatus();
    checkBtn.disabled = false;
  });

  resendBtn?.addEventListener("click", async () => {
    resendBtn.disabled = true;
    try {
      const resp = await api.post("/api/admin/auth/resend-verification/", {}, { skipAuthRedirect: true });
      setBanner("info", "Verification Link Sent", resp.message || "A new verification link has been sent to your email.");
      startCooldown(60);
    } catch (err) {
      setBanner("error", "Resend Throttled", err.message || "Please wait before requesting another email.");
    }
  });
}
