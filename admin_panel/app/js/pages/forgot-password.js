import { sendPasswordReset, mapFirebaseError } from "../services/firebase.js";

const form = document.getElementById("recoveryForm");
const emailInput = document.getElementById("adminEmail");
const submitBtn = document.getElementById("submitButton");
const confirmBanner = document.getElementById("confirmationBanner");
const errorBanner = document.getElementById("errorBanner");
const errorBannerText = document.getElementById("errorBannerText");

form?.addEventListener("submit", async (e) => {
  e.preventDefault();
  confirmBanner.classList.add("hidden");
  errorBanner.classList.add("hidden");

  if (!emailInput.checkValidity()) {
    emailInput.reportValidity();
    return;
  }

  const email = emailInput.value.trim();
  const origHtml = submitBtn.innerHTML;
  submitBtn.disabled = true;
  submitBtn.innerHTML = `<span class="material-symbols-outlined animate-spin text-base">progress_activity</span><span>Sending...</span>`;

  try {
    const resetPageUrl = new URL("reset-password.html", window.location.href).toString();
    await sendPasswordReset(email, resetPageUrl);
    confirmBanner.classList.remove("hidden");
  } catch (err) {
    // Protect against email enumeration: treat user-not-found identically to success
    if (err?.code === "auth/user-not-found") {
      confirmBanner.classList.remove("hidden");
    } else if (err?.code === "auth/too-many-requests") {
      errorBannerText.textContent = "Too many reset requests. Please wait a few minutes and try again.";
      errorBanner.classList.remove("hidden");
    } else {
      errorBannerText.textContent = mapFirebaseError(err);
      errorBanner.classList.remove("hidden");
    }
  } finally {
    submitBtn.disabled = false;
    submitBtn.innerHTML = origHtml;
  }
});
