#!/usr/bin/env python3
"""Generate non-secret frontend runtime-config.js for local or production mode."""
import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

ADMIN_PANEL_DIR = Path(__file__).resolve().parent.parent
OUT_PATH = ADMIN_PANEL_DIR / "app" / "config" / "runtime-config.js"

ALLOWED_PUBLIC_KEYS = {
    "ADMIN_API_BASE_URL": "apiBaseUrl",
    "PUBLIC_WEBSITE_URL": "publicWebsiteUrl",
    "FIREBASE_API_KEY": "apiKey",
    "FIREBASE_AUTH_DOMAIN": "authDomain",
    "FIREBASE_PROJECT_ID": "projectId",
    "FIREBASE_STORAGE_BUCKET": "storageBucket",
    "FIREBASE_MESSAGING_SENDER_ID": "messagingSenderId",
    "FIREBASE_APP_ID": "appId",
    "FIREBASE_MEASUREMENT_ID": "measurementId",
}

REQUIRED_PROD_FIREBASE_KEYS = ("apiKey", "authDomain", "projectId")


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        if k in ALLOWED_PUBLIC_KEYS:
            values[k] = v.strip().strip('"').strip("'")
    return values


def _is_localhost_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return host in {"localhost", "127.0.0.1", "0.0.0.0"} or host.startswith("192.168.") or host.startswith("10.")


def validate_production_payload(payload: dict) -> None:
    api_url = payload.get("apiBaseUrl", "")
    pub_url = payload.get("publicWebsiteUrl", "")
    fb = payload.get("firebaseConfig") or {}

    for label, url in (("ADMIN_API_BASE_URL", api_url), ("PUBLIC_WEBSITE_URL", pub_url)):
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError(f"Production build requires an https:// URL for {label}.")
        if _is_localhost_url(url):
            raise ValueError(f"Production build cannot use a local/LAN address for {label}: {url}")

    missing_fb = [k for k in REQUIRED_PROD_FIREBASE_KEYS if not fb.get(k) or "your-" in str(fb.get(k))]
    if missing_fb:
        raise ValueError(
            f"Production build requires valid Firebase web config fields: {', '.join(missing_fb)}."
        )


def build_config(mode: str = "local", env_file: Path | None = None) -> dict:
    if env_file is not None:
        source_path = env_file
    elif mode == "production":
        source_path = ADMIN_PANEL_DIR / ".env.production"
    else:
        source_path = ADMIN_PANEL_DIR / ".env"

    env = load_env(source_path)
    # Environment variables take precedence over file values when explicitly exported
    for key in ALLOWED_PUBLIC_KEYS:
        if os.environ.get(key):
            env[key] = os.environ[key].strip()

    firebase_cfg = {}
    for env_k, js_k in ALLOWED_PUBLIC_KEYS.items():
        if env_k.startswith("FIREBASE_") and env.get(env_k):
            firebase_cfg[js_k] = env[env_k]

    if mode == "production":
        api_base = env.get("ADMIN_API_BASE_URL", "").rstrip("/")
        pub_base = env.get("PUBLIC_WEBSITE_URL", "https://upayservices.com").rstrip("/")
    else:
        api_base = env.get("ADMIN_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
        pub_base = env.get("PUBLIC_WEBSITE_URL", "http://127.0.0.1:8000").rstrip("/")

    payload = {
        "mode": mode,
        "apiBaseUrl": api_base,
        "publicWebsiteUrl": pub_base,
        "firebaseConfig": firebase_cfg,
    }

    if mode == "production":
        validate_production_payload(payload)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(
        f"// Auto-generated ({mode} mode) by scripts/build_config.py — DO NOT COMMIT\n"
        f"window.__UPAY_ADMIN_CONFIG__ = {json.dumps(payload, indent=2)};\n",
        encoding="utf-8",
    )
    return payload


def main():
    parser = argparse.ArgumentParser(description="Build Admin Panel runtime-config.js.")
    parser.add_argument(
        "--mode",
        choices=("local", "production"),
        default=os.environ.get("ADMIN_BUILD_MODE", "local"),
        help="Target build mode (default: local).",
    )
    parser.add_argument(
        "--env-file",
        default="",
        help="Optional explicit path to env file.",
    )
    args = parser.parse_args()
    env_path = Path(args.env_file).resolve() if args.env_file else None
    try:
        build_config(mode=args.mode, env_file=env_path)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    print(f"Generated {OUT_PATH.relative_to(ADMIN_PANEL_DIR)} ({args.mode} mode) successfully.")


if __name__ == "__main__":
    main()
