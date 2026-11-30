from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from auth.dependencies import get_current_user
from supabase_client import get_supabase_admin


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)

security = HTTPBearer()


@router.post("/logout")
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    user=Depends(get_current_user)
):

    try:
        # "local" = hanya sesi ini yang dibatalkan, perangkat lain tetap login
        get_supabase_admin().auth.admin.sign_out(credentials.credentials, "local")

    except Exception as e:
        print("ERROR LOGOUT:", repr(e))
        raise HTTPException(status_code=500, detail="Logout gagal.")

    return {
        "message": "Logout berhasil!",
        "user_id": user.id
    }
