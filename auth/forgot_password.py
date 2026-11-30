import os

from fastapi import APIRouter
from pydantic import BaseModel, EmailStr

from supabase_client import supabase


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


@router.post("/forgot-password")
def forgot_password(
    data: ForgotPasswordRequest
):

    try:

        # kembali ke web dengan #access_token=...&type=recovery
        # URL ini harus terdaftar di Supabase > Authentication > URL Configuration
        frontend = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")

        supabase.auth.reset_password_for_email(
            str(data.email),
            {"redirect_to": f"{frontend}/"}
        )

    except Exception as e:

        print(
            "ERROR FORGOT PASSWORD:",
            repr(e)
        )

    return {
        "message": (
            "Jika email terdaftar, "
            "link reset password telah dikirim."
        )
    }
