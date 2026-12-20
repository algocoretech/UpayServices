import { getRuntimeConfig } from "../config.js";

const FIREBASE_VERSION = "11.0.2";
let _appPromise = null;

async function ensureFirebase() {
  if (_appPromise) return _appPromise;
  _appPromise = (async () => {
    const { firebaseConfig } = getRuntimeConfig();
    if (!firebaseConfig) {
      throw new Error("Firebase client configuration is missing.");
    }
    const [{ initializeApp, getApps }, authMod] = await Promise.all([
      import(`https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-app.js`),
      import(`https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-auth.js`),
    ]);
    const existing = getApps();
    const app = existing.length ? existing[0] : initializeApp(firebaseConfig);
    const auth = authMod.getAuth(app);
    return { app, auth, authMod };
  })();
  return _appPromise;
}

export async function signInWithEmail(email, password) {
  const { auth, authMod } = await ensureFirebase();
  const cred = await authMod.signInWithEmailAndPassword(auth, email, password);
  const idToken = await cred.user.getIdToken(true);
  return { user: cred.user, idToken };
}

export async function getCurrentIdToken(forceRefresh = false) {
  const { auth } = await ensureFirebase();
  if (!auth.currentUser) return null;
  return auth.currentUser.getIdToken(forceRefresh);
}

export async function sendVerificationEmailForCurrentUser() {
  const { auth, authMod } = await ensureFirebase();
  if (!auth.currentUser) throw new Error("No active Firebase session.");
  await authMod.sendEmailVerification(auth.currentUser);
}

export async function sendPasswordReset(email, continueUrl = null) {
  const { auth, authMod } = await ensureFirebase();
  const actionCodeSettings = continueUrl ? { url: continueUrl, handleCodeInApp: false } : undefined;
  await authMod.sendPasswordResetEmail(auth, email, actionCodeSettings);
}

export async function verifyResetCode(oobCode) {
  const { auth, authMod } = await ensureFirebase();
  return authMod.verifyPasswordResetCode(auth, oobCode);
}

export async function confirmReset(oobCode, newPassword) {
  const { auth, authMod } = await ensureFirebase();
  return authMod.confirmPasswordReset(auth, oobCode, newPassword);
}

export async function updateFirebasePassword(currentPassword, newPassword, fallbackEmail = "") {
  const { auth, authMod } = await ensureFirebase();
  if (typeof auth.authStateReady === "function") {
    await auth.authStateReady();
  }
  let user = auth.currentUser;
  if (!user && fallbackEmail) {
    const signInCred = await authMod.signInWithEmailAndPassword(auth, fallbackEmail, currentPassword);
    user = signInCred.user;
  }
  if (!user || !user.email) {
    throw new Error("Please re-authenticate before changing password.");
  }
  const cred = authMod.EmailAuthProvider.credential(user.email, currentPassword);
  await authMod.reauthenticateWithCredential(user, cred);
  await authMod.updatePassword(user, newPassword);
  return user.getIdToken(true);
}

export async function firebaseSignOut() {
  try {
    const { auth, authMod } = await ensureFirebase();
    await authMod.signOut(auth);
  } catch (err) {
    console.warn("Firebase signOut warning:", err);
  }
}

export function mapFirebaseError(err) {
  const code = err?.code || "";
  switch (code) {
    case "auth/invalid-credential":
    case "auth/wrong-password":
    case "auth/user-not-found":
      return "Invalid email or password.";
    case "auth/too-many-requests":
      return "Too many failed attempts. Please wait before trying again.";
    case "auth/user-disabled":
      return "This account has been disabled.";
    case "auth/invalid-email":
      return "Please enter a valid email address.";
    case "auth/expired-action-code":
      return "This reset link has expired. Please request a new one.";
    case "auth/invalid-action-code":
      return "This reset link is invalid or has already been used.";
    case "auth/weak-password":
      return "Password is too weak. Use at least 8 characters with letters and numbers.";
    default:
      return err?.message || "Authentication failed.";
  }
}
