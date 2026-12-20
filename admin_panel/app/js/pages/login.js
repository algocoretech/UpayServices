import { api } from "../services/api.js";
import {
  signInWithEmail,
  sendVerificationEmailForCurrentUser,
  firebaseSignOut,
  mapFirebaseError,
} from "../services/firebase.js";

const form = document.getElementById("admin-login-form");
const emailInput = document.getElementById("admin-email");
const pwdInput = document.getElementById("admin-password");
const toggleBtn = document.getElementById("toggle-pwd-btn");
const pwdIcon = document.getElementById("pwd-icon");
const submitBtn = document.getElementById("submit-signin");
const submitText = document.getElementById("submit-signin-text");
const alertBox = document.getElementById("login-alert");
const alertText = document.getElementById("login-alert-text");
const resendVerifyBtn = document.getElementById("resend-firebase-verify-btn");

function showAlert(msg, showVerifyBtn = false) {
  alertText.textContent = msg;
  alertBox.classList.remove("hidden");
  if (showVerifyBtn) {
    resendVerifyBtn.classList.remove("hidden");
  } else {
    resendVerifyBtn.classList.add("hidden");
  }
}

function hideAlert() {
  alertBox.classList.add("hidden");
  resendVerifyBtn.classList.add("hidden");
}

toggleBtn?.addEventListener("click", () => {
  const isPwd = pwdInput.getAttribute("type") === "password";
  pwdInput.setAttribute("type", isPwd ? "text" : "password");
  pwdIcon.textContent = isPwd ? "visibility_off" : "visibility";
});

// Check if already authenticated
(async () => {
  try {
    await api.get("/api/admin/auth/me/", { skipAuthRedirect: true });
    window.location.replace("dashboard.html");
  } catch {
    // Expected when not logged in
  }
})();

resendVerifyBtn?.addEventListener("click", async () => {
  resendVerifyBtn.disabled = true;
  try {
    await sendVerificationEmailForCurrentUser();
    showAlert("Verification email sent via Firebase. Please verify your email and log in again.", false);
  } catch (err) {
    showAlert(mapFirebaseError(err), false);
  } finally {
    resendVerifyBtn.disabled = false;
  }
});

form?.addEventListener("submit", async (e) => {
  e.preventDefault();
  hideAlert();

  const email = emailInput.value.trim();
  const password = pwdInput.value;
  if (!email || !password) {
    showAlert("Please enter your email and password.");
    return;
  }

  submitBtn.disabled = true;
  submitText.textContent = "Signing in...";

  try {
    const { user, idToken } = await signInWithEmail(email, password);
    if (!user.emailVerified) {
      showAlert(
        "Your email address is not verified in Firebase yet. Please verify your email before signing in.",
        true
      );
      return;
    }

    const resp = await api.post(
      "/api/admin/auth/login/",
      {
        id_token: idToken,
        device_label: navigator.userAgent.slice(0, 120),
      },
      { skipAuthRedirect: true }
    );

    if (resp.status === "authenticated") {
      window.location.href = "dashboard.html";
      return;
    }

    if (resp.status === "verification_required") {
      sessionStorage.setItem("upay_pending_email", resp.masked_email || "");
      window.location.href = "verify-device.html";
      return;
    }

    showAlert(resp.message || "Unable to complete sign-in.");
  } catch (err) {
    if (err.name === "ApiError") {
      if (err.data?.code === "email_not_verified") {
        showAlert(err.message, true);
      } else {
        await firebaseSignOut();
        showAlert(err.message);
      }
    } else {
      showAlert(mapFirebaseError(err));
    }
  } finally {
    submitBtn.disabled = false;
    submitText.textContent = "Login";
  }
});
