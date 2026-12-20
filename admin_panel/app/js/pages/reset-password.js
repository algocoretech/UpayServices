import {
  verifyResetCode,
  confirmReset,
  signInWithEmail,
  firebaseSignOut,
  mapFirebaseError,
} from "../services/firebase.js";
import { api } from "../services/api.js";

const params = new URLSearchParams(window.location.search);
const oobCode = params.get("oobCode") || "";

const stateLoading = document.getElementById("state-loading");
const stateDefault = document.getElementById("state-default");
const stateSuccess = document.getElementById("state-success");
const stateExpired = document.getElementById("state-expired");
const subtitle = document.getElementById("reset-email-subtitle");

const newPwd = document.getElementById("new-password");
const confirmPwd = document.getElementById("confirm-password");
const mismatchErr = document.getElementById("mismatch-error");
const mismatchErrText = document.getElementById("mismatch-error-text");
const form = document.getElementById("reset-form");
const submitBtn = document.getElementById("submit-reset-btn");

let verifiedEmail = "";

function showState(name) {
  [stateLoading, stateDefault, stateSuccess, stateExpired].forEach((el) => el.classList.add("hidden"));
  if (name === "default") {
    stateDefault.classList.remove("hidden");
    stateDefault.classList.add("flex");
  } else if (name === "success") {
    stateSuccess.classList.remove("hidden");
    stateSuccess.classList.add("flex");
  } else {
    stateExpired.classList.remove("hidden");
    stateExpired.classList.add("flex");
  }
}

document.querySelectorAll(".toggle-vis").forEach((btn) => {
  btn.addEventListener("click", () => {
    const input = document.getElementById(btn.dataset.target);
    const icon = btn.querySelector("span");
    const isPwd = input.type === "password";
    input.type = isPwd ? "text" : "password";
    icon.textContent = isPwd ? "visibility_off" : "visibility";
  });
});

function setRule(id, ok) {
  const el = document.getElementById(id);
  const icon = el.querySelector("span");
  icon.textContent = ok ? "check_circle" : "radio_button_unchecked";
  el.classList.toggle("text-secondary", ok);
  el.classList.toggle("text-on-surface-variant", !ok);
}

function validateStrength() {
  const v = newPwd.value;
  const c = confirmPwd.value;
  const okLen = v.length >= 8;
  const okUp = /[A-Z]/.test(v);
  const okLow = /[a-z]/.test(v);
  const okNum = /\d/.test(v);
  setRule("rule-length", okLen);
  setRule("rule-upper", okUp);
  setRule("rule-lower", okLow);
  setRule("rule-number", okNum);

  if (c && v !== c) {
    mismatchErrText.textContent = "Passwords do not match. Please check and try again.";
    mismatchErr.classList.remove("hidden");
    mismatchErr.classList.add("flex");
    return false;
  }
  mismatchErr.classList.add("hidden");
  mismatchErr.classList.remove("flex");
  return okLen && okUp && okLow && okNum && v === c;
}

newPwd?.addEventListener("input", validateStrength);
confirmPwd?.addEventListener("input", validateStrength);

(async () => {
  if (!oobCode) {
    showState("expired");
    return;
  }
  try {
    verifiedEmail = await verifyResetCode(oobCode);
    if (verifiedEmail) {
      subtitle.textContent = `Create a new password for ${verifiedEmail}.`;
    }
    showState("default");
  } catch {
    showState("expired");
  }
})();

form?.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!validateStrength()) {
    mismatchErrText.textContent = "Please meet all password requirements and confirm both fields match.";
    mismatchErr.classList.remove("hidden");
    mismatchErr.classList.add("flex");
    return;
  }
  submitBtn.disabled = true;
  try {
    await confirmReset(oobCode, newPwd.value);
    // Authenticate briefly with the newly set password to obtain a verified Firebase ID token
    // so the backend can safely revoke existing trusted devices and active sessions.
    if (verifiedEmail) {
      try {
        const { idToken } = await signInWithEmail(verifiedEmail, newPwd.value);
        await api.post(
          "/api/admin/auth/password-reset-ack/",
          { id_token: idToken },
          {
            skipAuthRedirect: true,
            headers: { Authorization: `Bearer ${idToken}` },
          }
        );
      } catch (_) {
        // Password reset itself succeeded in Firebase; do not block success UI or expose tokens
      } finally {
        await firebaseSignOut();
      }
    }
    showState("success");
  } catch (err) {
    if (err?.code === "auth/expired-action-code" || err?.code === "auth/invalid-action-code") {
      showState("expired");
    } else {
      mismatchErrText.textContent = mapFirebaseError(err);
      mismatchErr.classList.remove("hidden");
      mismatchErr.classList.add("flex");
    }
  } finally {
    submitBtn.disabled = false;
  }
});
