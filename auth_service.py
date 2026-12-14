import json
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class AuthServiceError(Exception):
    """A safe, user-facing authentication error."""



def get_supabase_config():
    import os
    import streamlit as st
    from streamlit.errors import StreamlitSecretNotFoundError

    # First, try to read Streamlit secrets
    try:
        settings = st.secrets["supabase"]
    except (StreamlitSecretNotFoundError, KeyError):
        settings = {}

    # Read environment variables first.
    # If unavailable, use values from secrets.toml.
    try:
        url = (
            os.getenv("SUPABASE_URL")
            or settings.get("url", "")
        ).strip()

        anon_key = (
            os.getenv("SUPABASE_ANON_KEY")
            or settings.get("anon_key", "")
        ).strip()

    except (AttributeError, TypeError):
        raise AuthServiceError(
            "Supabase settings must include a project URL and anon key."
        ) from None

    if not url and not anon_key:
        return None

    if not url or not anon_key:
        raise AuthServiceError(
            "Supabase settings must include a project URL and anon key."
        )

    return {"url": url, "anon_key": anon_key}



def _validate_config(config):
    try:
        url = config["url"].rstrip("/")
        anon_key = config["anon_key"]
        parsed_url = urlsplit(url)
    except (KeyError, AttributeError, TypeError, ValueError):
        raise AuthServiceError("Supabase authentication settings are invalid.") from None

    local_http = parsed_url.hostname in {"localhost", "127.0.0.1"}
    if (
        not parsed_url.hostname
        or parsed_url.scheme not in ({"https", "http"} if local_http else {"https"})
        or not anon_key
        or parsed_url.username
        or parsed_url.password
        or parsed_url.query
        or parsed_url.fragment
    ):
        raise AuthServiceError("Supabase authentication settings are invalid.")
    return url, anon_key


def _request(config, endpoint, payload=None, access_token=None, error_message=None):
    url, anon_key = _validate_config(config)
    headers = {
        "apikey": anon_key,
        "Content-Type": "application/json",
    }
    if access_token:
        headers["Authorization"] = f"Bearer {access_token}"
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        f"{url}/auth/v1/{endpoint}",
        data=body,
        headers=headers,
        method="POST",
    )

    try:
        with urlopen(request, timeout=10) as response:
            response_body = response.read()
            if not response_body:
                return None
            result = json.loads(response_body.decode("utf-8"))
    except HTTPError as error:
        status = error.code
        import logging
        import re

        try:
            response_body = error.read(8192)
        except OSError:
            response_body = b""
        finally:
            error.close()

        diagnostic = {"http_status": status}
        try:
            error_payload = json.loads(response_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            error_payload = None

        if isinstance(error_payload, dict):
            sensitive_field = re.compile(
                r"""(?ix)
                (["']?\b(?:password|passphrase|access[_\s-]?token|refresh[_\s-]?token|
                id[_\s-]?token|token|authorization|api[_\s-]?key|apikey|email|phone|
                mobile|name|user|address|date[_\s-]?of[_\s-]?birth|full[_\s-]?name|
                user[_\s-]?(?:id|email))\b["']?\s*[:=]\s*)
                (?:"[^"]*"|'[^']*'|[^,\s;}]+)
                """
            )
            private_patterns = (
                (re.compile(r"(?i)\bBearer\s+\S+"), "[redacted-token]"),
                (
                    re.compile(r"\bsb_(?:publishable|secret)_[A-Za-z0-9_-]+\b"),
                    "[redacted-api-key]",
                ),
                (
                    re.compile(r"\beyJ[A-Za-z0-9_-]*\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
                    "[redacted-token]",
                ),
                (
                    re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"),
                    "[redacted-email]",
                ),
                (
                    re.compile(r"(?<!\w)\+?\d[\d().\s-]{6,}\d(?!\w)"),
                    "[redacted-number]",
                ),
                (
                    re.compile(
                        r"\b\d{1,6}\s+(?:[\w.-]+\s+){0,4}"
                        r"(?:street|st|road|rd|avenue|ave|lane|ln|drive|dr|"
                        r"court|ct|boulevard|blvd)\b",
                        re.IGNORECASE,
                    ),
                    "[redacted-address]",
                ),
                (
                    re.compile(
                        r"\b(?:User|Name)\s+[A-Z][A-Za-z'-]*"
                        r"(?:\s+[A-Z][A-Za-z'-]*){0,2}\b"
                    ),
                    "[redacted-person]",
                ),
                (re.compile(r"\b[A-Za-z0-9_-]{32,}\b"), "[redacted-value]"),
            )

            def safe_text(value):
                if not isinstance(value, str):
                    return None
                text = sensitive_field.sub(r"\1[redacted]", value[:512])
                for pattern, replacement in private_patterns:
                    text = pattern.sub(replacement, text)
                text = re.sub(r"[\r\n\t]+", " ", text)
                text = re.sub(r"\s{2,}", " ", text).strip()
                return text or None

            for field in ("code", "error_code"):
                value = error_payload.get(field)
                if isinstance(value, (str, int)):
                    value = str(value).strip()
                    if re.fullmatch(r"[a-z][a-z0-9_.-]{0,63}", value):
                        diagnostic["supabase_error_code"] = value
                        break

            for field in ("error", "error_description", "message", "msg"):
                value = safe_text(error_payload.get(field))
                if value:
                    diagnostic[field] = value

        logging.getLogger(__name__).warning(
            "Supabase Auth HTTPError: %s",
            json.dumps(diagnostic, sort_keys=True),
        )
        if status == 429:
            raise AuthServiceError(
                "Too many authentication attempts. Please wait and try again."
            ) from None
        if status >= 500:
            raise AuthServiceError(
                "The authentication service is temporarily unavailable."
            ) from None
        raise AuthServiceError(
            error_message or "The authentication request could not be completed."
        ) from None
    except (URLError, TimeoutError, OSError):
        raise AuthServiceError(
            "Could not reach the authentication service. Please try again."
        ) from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise AuthServiceError(
            "The authentication service returned an invalid response."
        ) from None

    if result is not None and not isinstance(result, dict):
        raise AuthServiceError(
            "The authentication service returned an invalid response."
        )
    return result


def _session_from_response(response, fallback_user=None):
    if not isinstance(response, dict):
        return None

    session = response.get("session")
    if isinstance(session, dict):
        session_data = session
    else:
        session_data = response

    access_token = session_data.get("access_token")
    refresh_token = session_data.get("refresh_token")
    user = session_data.get("user") or response.get("user") or fallback_user
    if not access_token or not refresh_token or not isinstance(user, dict):
        return None

    email = user.get("email") or ""
    metadata = user.get("user_metadata") or {}
    if not isinstance(metadata, dict):
        metadata = {}
    name = metadata.get("full_name") or metadata.get("name") or email or "User"
    try:
        expires_at = float(
            session_data.get("expires_at")
            or time.time() + float(session_data.get("expires_in", 3600))
        )
    except (TypeError, ValueError):
        raise AuthServiceError(
            "The authentication service returned an invalid session."
        ) from None

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_at": expires_at,
        "user": {
            "id": user.get("id"),
            "name": name,
            "email": email,
        },
    }


def sign_up(config, name, email, password):
    response = _request(
        config,
        "signup",
        {
            "email": email,
            "password": password,
            "data": {"full_name": name},
        },
        error_message=(
            "Sign-up could not be completed. Check your details or try logging in."
        ),
    )
    session = _session_from_response(response)
    if session is None and not (isinstance(response, dict) and response.get("user")):
        raise AuthServiceError(
            "The authentication service did not return an account. Please try again."
        )
    return session


def sign_in(config, email, password):
    response = _request(
        config,
        "token?grant_type=password",
        {"email": email, "password": password},
        error_message="Email or password is incorrect.",
    )
    session = _session_from_response(response)
    if session is None:
        raise AuthServiceError(
            "The authentication service did not return a valid sign-in session."
        )
    return session


def refresh_session(config, current_session):
    try:
        refresh_token = current_session["refresh_token"]
        current_user = current_session["user"]
    except (KeyError, TypeError):
        raise AuthServiceError("Your sign-in has expired. Please log in again.") from None

    response = _request(
        config,
        "token?grant_type=refresh_token",
        {"refresh_token": refresh_token},
        error_message="Your sign-in has expired. Please log in again.",
    )
    session = _session_from_response(response, fallback_user=current_user)
    if session is None:
        raise AuthServiceError("Your sign-in has expired. Please log in again.")
    return session


def log_out(config, current_session):
    try:
        access_token = current_session["access_token"]
    except (KeyError, TypeError):
        raise AuthServiceError("Your sign-in has expired. Please log in again.") from None

    _request(
        config,
        "logout",
        access_token=access_token,
        error_message="The provider could not revoke your sign-in session.",
    )
