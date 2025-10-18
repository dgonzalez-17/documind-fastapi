from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from app.services.auth_service import AuthService
from app.schemas.user import UserOut # Para tipado
from app.schemas.user import MongoBaseSchema
from app.models.user import ROLE_ADMIN
from bson import ObjectId

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")
auth_service = AuthService()

# Función para convertir el doc de MongoDB a Pydantic (UserOut)
def serialize_user(user_doc: dict) -> UserOut:
    user_doc['id'] = str(user_doc['_id'])
    del user_doc['hashed_password']
    return UserOut(**user_doc)


async def get_current_user(token: str = Depends(oauth2_scheme)) -> UserOut:
    """
    Dependencia: Obtiene el usuario actual a partir del token JWT.
    
    Args:
        token: Token JWT del encabezado Authorization
        
    Returns:
        UserOut: Datos del usuario autenticado
        
    Raises:
        HTTPException: Si el token es inválido, expiró o el usuario no existe
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No se proporcionó token de autenticación",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    try:
        # Usar el AuthService para validar el token y obtener el usuario
        user = await auth_service.get_current_user(token)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token inválido o expirado",
                headers={"WWW-Authenticate": "Bearer"},
            )
            
        return user
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error en get_current_user: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al procesar la autenticación"
        )


async def get_current_active_user(current_user: UserOut = Depends(get_current_user)):
    """Dependencia: Verifica que el usuario esté activo."""
    if not current_user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Usuario inactivo")
    return current_user

async def is_admin(current_user: UserOut = Depends(get_current_active_user)):
    """Dependencia: Verifica que el usuario sea administrador."""
    if current_user.role != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Se requieren permisos de administrador"
        )
    return current_user