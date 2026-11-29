import os
from urllib.parse import urlencode

from dotenv import load_dotenv
from fastapi import APIRouter, Cookie
from fastapi.responses import RedirectResponse
from supabase_auth.helpers import generate_pkce_challenge, generate_pkce_verifier
from supabase_client import SUPABASE_URL, get_supabase_auth

load_dotenv()

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")

# code_verifier PKCE disimpan di cookie browser masing-masing user, bukan di server,
# supaya orang yang login bersamaan tidak saling menimpa.
COOKIE_PKCE = "lb_pkce"
PATH_COOKIE = "/api/auth/google"


@router.get("/google")
@router.post("/google")  # frontend memanggilnya dengan POST
def google_login():
    # Diarahkan ke backend dulu: cookie hanya andal dipasang saat browser membuka backend langsung,
    # tidak lewat fetch lintas domain dari frontend.
    return {"url": f"{BACKEND_URL}/api/auth/google/start"}


@router.get("/google/start")
def google_start():
    verifier = generate_pkce_verifier()
    query = urlencode({
        "provider": "google",
        "redirect_to": f"{BACKEND_URL}/api/auth/google/callback",
        "code_challenge": generate_pkce_challenge(verifier),
        "code_challenge_method": "s256",
    })

    response = RedirectResponse(url=f"{SUPABASE_URL}/auth/v1/authorize?{query}", status_code=302)
    response.set_cookie(
        COOKIE_PKCE,
        verifier,
        max_age=600,
        path=PATH_COOKIE,
        httponly=True,
        secure=BACKEND_URL.startswith("https"),
        samesite="lax",  # tetap terkirim saat Supabase mengarahkan balik ke callback
    )
    return response


@router.get("/google/callback")
def google_callback(
    code: str | None = None,
    error: str | None = None,
    verifier: str | None = Cookie(None, alias=COOKIE_PKCE),
):
    print("GOOGLE CALLBACK DIPANGGIL, code ada:", bool(code), "cookie ada:", bool(verifier), "error:", error)

    gagal = RedirectResponse(
        url=f"{FRONTEND_URL}/#error=Login%20Google%20gagal",
        status_code=302,
    )
    gagal.delete_cookie(COOKIE_PKCE, path=PATH_COOKIE)

    if error or not code or not verifier:
        return gagal

    try:
        result = get_supabase_auth().auth.exchange_code_for_session(
            {"auth_code": code, "code_verifier": verifier}
        )

        if not result.user or not result.session:
            return gagal

        user = result.user
        session = result.session
        metadata = user.user_metadata or {}

        params = urlencode({
            "access_token": session.access_token,
            "refresh_token": session.refresh_token or "",
            "email": user.email or "",
            "name": metadata.get("full_name") or metadata.get("name") or "",
            "picture": metadata.get("avatar_url") or metadata.get("picture") or "",
        })

        response = RedirectResponse(url=f"{FRONTEND_URL}/#{params}", status_code=302)
        response.delete_cookie(COOKIE_PKCE, path=PATH_COOKIE)
        return response

    except Exception as e:
        print("ERROR GOOGLE CALLBACK:", repr(e))
        return gagal