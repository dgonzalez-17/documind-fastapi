from typing import List, Optional, Dict, Any
from bson import ObjectId
from datetime import datetime, timezone

from fastapi import HTTPException, status

from app.core.database import db, USER_COLLECTION
from app.models.user import User, ROLE_ADMIN, ROLE_NORMAL
from app.schemas.user import UserCreate, UserUpdate, UserOut

class UserService:
    @staticmethod
    async def format_user(user_dict: dict) -> dict:
        """Formatea un usuario para la respuesta."""
        if not user_dict:
            return None
            
        # Asegurar que el usuario tenga un username
        if 'username' not in user_dict:
            user_dict['username'] = user_dict.get('email', '').split('@')[0]
        
        # Convertir ObjectId a string para la respuesta
        if '_id' in user_dict:
            user_dict['id'] = str(user_dict.pop('_id'))
            
        return user_dict

    @classmethod
    async def get_user_by_id(cls, user_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene un usuario por su ID."""
        try:
            return await db[USER_COLLECTION].find_one({"_id": ObjectId(user_id)})
        except Exception:
            return None

    @classmethod
    async def get_user_by_email(cls, email: str) -> Optional[Dict[str, Any]]:
        """Obtiene un usuario por su email."""
        return await db[USER_COLLECTION].find_one({"email": email})

    @classmethod
    async def get_user_by_username(cls, username: str) -> Optional[Dict[str, Any]]:
        """Obtiene un usuario por su nombre de usuario."""
        return await db[USER_COLLECTION].find_one({"username": username})

    @classmethod
    async def list_users(cls, skip: int = 0, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Lista todos los usuarios con paginación.
        
        Args:
            skip: Número de documentos a omitir
            limit: Número máximo de documentos a devolver
            
        Returns:
            Lista de usuarios con los campos formateados
        """
        cursor = db[USER_COLLECTION].find().skip(skip).limit(limit)
        users = await cursor.to_list(length=limit)
        return [await cls.format_user(user) for user in users if user]
        
    @classmethod
    async def count_users(cls) -> int:
        """
        Cuenta el número total de usuarios en la base de datos.
        
        Returns:
            Número total de usuarios
        """
        return await db[USER_COLLECTION].count_documents({})

    @classmethod
    async def create_user(cls, user_data: UserCreate) -> Dict[str, Any]:
        """Crea un nuevo usuario."""
        # Verificar si el email ya existe
        if await cls.get_user_by_email(user_data.email):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El email ya está registrado"
            )
            
        # Verificar si el username ya existe
        if await cls.get_user_by_username(user_data.username):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El nombre de usuario ya está en uso"
            )
            
        from app.services.auth_service import pwd_context
        
        # Crear el diccionario de datos del usuario
        user_dict = user_data.dict()
        
        # Hashear la contraseña antes de guardarla
        user_dict['password'] = pwd_context.hash(user_data.password)
        user_dict['created_at'] = datetime.now(timezone.utc)
        
        # Insertar el usuario en la base de datos
        result = await db[USER_COLLECTION].insert_one(user_dict)
        
        # Obtener el usuario recién creado
        created_user = await cls.get_user_by_id(str(result.inserted_id))
        return await cls.format_user(created_user)

    @classmethod
    async def update_user(
        cls, 
        user_id: str, 
        user_data: UserUpdate, 
        current_user: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Actualiza un usuario existente."""
        update_data = user_data.dict(exclude_unset=True)
        
        # Verificar si el usuario existe
        user = await cls.get_user_by_id(user_id)
        if not user:
            return None
            
        # Verificar permisos
        is_admin = current_user.get('role') == ROLE_ADMIN
        is_own_profile = str(user['_id']) == current_user.get('id')
        
        if not (is_admin or is_own_profile):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para actualizar este usuario"
            )
            
        # Si se está actualizando el username, verificar que no esté en uso
        if 'username' in update_data:
            existing_user = await cls.get_user_by_username(update_data['username'])
            if existing_user and str(existing_user['_id']) != user_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="El nombre de usuario ya está en uso"
                )
        
        # Si no es admin, no puede cambiar el rol ni el estado
        if not is_admin:
            update_data.pop('role', None)
            update_data.pop('is_active', None)
            
        # Actualizar el usuario
        result = await db[USER_COLLECTION].update_one(
            {"_id": ObjectId(user_id)},
            {"$set": update_data}
        )
        
        if result.modified_count == 0:
            return None
            
        # Obtener el usuario actualizado
        updated_user = await cls.get_user_by_id(user_id)
        return await cls.format_user(updated_user)

    @classmethod
    async def delete_user(cls, user_id: str) -> bool:
        """Elimina un usuario por su ID."""
        result = await db[USER_COLLECTION].delete_one({"_id": ObjectId(user_id)})
        return result.deleted_count > 0
