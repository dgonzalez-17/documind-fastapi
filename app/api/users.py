from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.user import UserOut, UserUpdate
from app.core.security import get_current_active_user
from app.models.user import ROLE_ADMIN
from app.services.user_service import UserService

# Modelo para la respuesta paginada
class PaginatedResponse(BaseModel):
    items: List[UserOut]
    total: int
    page: int
    size: int
    pages: int

router = APIRouter()

@router.get("/", response_model=PaginatedResponse)
async def list_users(
    page: int = Query(1, ge=1, description="Número de página"),
    size: int = Query(10, ge=1, le=100, description="Tamaño de la página (máx. 100)"),
    current_user: UserOut = Depends(get_current_active_user)
):
    """
    Lista todos los usuarios con paginación (solo para administradores).
    
    Parámetros:
    - page: Número de página (comenzando en 1)
    - size: Cantidad de elementos por página (máximo 100)
    
    Ejemplo: /api/v1/users?page=1&size=10
    """
    if current_user.role != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tiene permisos para ver la lista de usuarios"
        )
    
    # Calcular skip basado en la página
    skip = (page - 1) * size
    
    # Obtener usuarios y total usando el servicio
    users = await UserService.list_users(skip=skip, limit=size)
    total_users = await UserService.count_users()
    
    # Calcular el número total de páginas
    total_pages = (total_users + size - 1) // size
    
    # Convertir cada usuario al modelo de salida
    items = [UserOut.model_validate(user) for user in users if user]
    
    return {
        "items": items,
        "total": total_users,
        "page": page,
        "size": size,
        "pages": total_pages
    }

@router.get("/{user_id}", response_model=UserOut)
async def get_user(
    user_id: str,
    current_user: UserOut = Depends(get_current_active_user)
):
    """
    Obtiene los detalles de un usuario específico por ID.
    Solo accesible para administradores o el propio usuario.
    """
    # Verificar permisos
    if current_user.role != ROLE_ADMIN and str(current_user.id) != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tiene permisos para ver este usuario"
        )
    
    # Obtener el usuario usando el servicio
    user = await UserService.get_user_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )
        
    return UserOut.model_validate(user)

@router.put("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: str,
    user_data: UserUpdate,
    current_user: UserOut = Depends(get_current_active_user)
):
    """
    Actualiza un usuario existente.
    - Un administrador puede actualizar a cualquier usuario.
    - Un usuario normal solo puede actualizar su propio perfil.
    """
    # Verificar si el usuario existe
    user = await UserService.get_user_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )
    
    # Actualizar el usuario usando el servicio
    updated_user = await UserService.update_user(
        user_id=user_id,
        user_data=user_data,
        current_user=current_user.dict()
    )
    
    if not updated_user:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al actualizar el usuario"
        )
        
    return UserOut.model_validate(updated_user)

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    current_user: UserOut = Depends(get_current_active_user)
):
    """
    Elimina un usuario (solo para administradores).
    No se permite la auto-eliminación.
    """
    if current_user.role != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo los administradores pueden eliminar usuarios"
        )
    
    if str(current_user.id) == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No puede eliminarse a sí mismo"
        )
    
    # Verificar si el usuario existe
    user = await UserService.get_user_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Usuario no encontrado"
        )
    
    # Eliminar el usuario usando el servicio
    result = await UserService.delete_user(user_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error al eliminar el usuario"
        )
    
    return None
