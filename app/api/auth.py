from fastapi import APIRouter, Depends, status
from app.services.auth_service import AuthService
from app.schemas.user import UserCreate, TokenResponse, UserOut, UserLogin
from app.core.security import get_current_active_user, oauth2_scheme

router = APIRouter()
auth_service = AuthService()

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate):
    """
    Registra un nuevo usuario y retorna el usuario con su token.
    """
    user, token = await auth_service.register_user(user_data)
    return TokenResponse(
        access_token=token,
        user=UserOut.model_validate(user)
    )

@router.post("/token", response_model=TokenResponse)
async def login(user_credentials: UserLogin):
    """
    Endpoint para el Login. Retorna el Access Token y la info del usuario.
    Acepta un body en formato JSON con email y password.
    """
    user, token = await auth_service.login_user(user_credentials)
    return TokenResponse(
        access_token=token,
        user=UserOut.model_validate(user)
    )

@router.get("/me", response_model=TokenResponse)
async def read_users_me(
    current_user: UserOut = Depends(get_current_active_user), 
    token: str = Depends(oauth2_scheme)
):
    """
    Obtiene la información del usuario actualmente autenticado y el token.
    """
    return TokenResponse(
        access_token=token,
        user=current_user
    )