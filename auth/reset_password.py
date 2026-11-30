import base64
import json
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from supabase_client import (
    supabase,
    get_supabase_admin
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


class ResetPasswordRequest(BaseModel):
    access_token: str
    new_password: str


def dari_link_reset(token: str) -> bool:
    """True kalau sesi token ini dibuat lewat link email dalam 1 jam terakhir.

    Hanya dipanggil setelah token diverifikasi Supabase, jadi isinya bisa dipercaya.
    """
    isi = token.split(".")[1]
    klaim = json.loads(base64.urlsafe_b64decode(isi + "=" * (-len(isi) % 4)))

    return any(
        a.get("method") in ("recovery", "otp") and time.time() - a.get("timestamp", 0) < 3600
        for a in klaim.get("amr") or []
    )


@router.post("/reset-password")
def reset_password(
    data: ResetPasswordRequest
):

    try:

        # =================================================
        # 1. VALIDASI ACCESS TOKEN
        # =================================================

        result = supabase.auth.get_user(
            data.access_token
        )

        if not result or not result.user:

            raise HTTPException(
                status_code=401,
                detail=(
                    "Token reset password "
                    "tidak valid atau sudah expired."
                )
            )


        user_id = result.user.id

        if not dari_link_reset(data.access_token):

            raise HTTPException(
                status_code=403,
                detail=(
                    "Ganti password hanya bisa lewat link reset di email. "
                    "Kalau sudah login, pakai menu edit profil."
                )
            )

        print("====================================")
        print("🔐 RESET PASSWORD")
        print("USER ID:", user_id)
        print("EMAIL:", result.user.email)
        print("====================================")


        # =================================================
        # 2. VALIDASI PASSWORD BARU
        # =================================================

        if len(data.new_password) < 8:

            raise HTTPException(
                status_code=400,
                detail="Password minimal 8 karakter."
            )


        # =================================================
        # 3. AMBIL ADMIN CLIENT
        # =================================================

        admin = get_supabase_admin()


        # =================================================
        # 4. UPDATE PASSWORD USER
        # =================================================

        admin.auth.admin.update_user_by_id(
            user_id,
            {
                "password": data.new_password
            }
        )


        print(
            "✅ PASSWORD BERHASIL DIUBAH"
        )


        # =================================================
        # 5. RESPONSE
        # =================================================

        return {
            "success": True,
            "message": "Password berhasil diubah."
        }


    except HTTPException:

        raise


    except Exception as e:

        print(
            "❌ ERROR RESET PASSWORD:",
            repr(e)
        )

        raise HTTPException(
            status_code=400,
            detail=(
                f"Reset password gagal: {str(e)}"
            )
        )