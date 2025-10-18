import jwt
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any

from passlib.context import CryptContext
from fastapi import HTTPException, status
from bson import ObjectId, errors

from app.core.config import settings
from app.core.database import db, TOKEN_COLLECTION
from app.models.user import Token, ROLE_ADMIN, ROLE_NORMAL
from app.schemas.user import UserCreate, UserLogin, UserUpdate, UserOut
from app.services.user_service import UserService

# Contexto de Hash de Contraseñas (Password Hashing)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Duración del Access Token (ej. 30 minutos)
ACCESS_TOKEN_EXPIRE_MINUTES = 30
# Duración de la sesión en BD (ej. 7 días, para manejar el TTL)
TOKEN_DB_EXPIRE_DAYS = 7 

class AuthService:
    
    # --- UTILS DE SEGURIDAD ---
    
    @staticmethod
    def get_password_hash(password: str) -> str:
        """Genera el hash de una contraseña."""
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verifica una contraseña hasheada."""
        return pwd_context.verify(plain_password, hashed_password)

    @staticmethod
    def create_access_token(data: dict) -> str:
        """Crea un Access Token JWT con fecha de expiración."""
        to_encode = data.copy()
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(
            to_encode, 
            settings.SECRET_KEY, 
            algorithm=settings.ALGORITHM
        )
        return encoded_jwt

    async def decode_access_token(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Decodifica el Access Token y verifica si existe en la BD y no ha expirado.
        
        Args:
            token: Token JWT a decodificar
            
        Returns:
            dict: Datos del usuario si el token es válido, None en caso contrario
        """
        try:
            if not token:
                print("Token vacío")
                return None
                
            # 1. Decodificar JWT
            try:
                payload = jwt.decode(
                    token, 
                    settings.SECRET_KEY, 
                    algorithms=[settings.ALGORITHM]
                )
            except jwt.ExpiredSignatureError:
                print("Token expirado")
                return None
            except jwt.JWTError as e:
                print(f"Error al decodificar el token: {str(e)}")
                return None
                
            user_id: str = payload.get("sub")
            if not user_id:
                print("Token sin sub (user_id)")
                return None
            
            # 2. Verificar existencia del token en la colección (por el TTL)
            db_token_doc = await db[TOKEN_COLLECTION].find_one(
                {"token": token}
            )
            if not db_token_doc:
                print("Token no encontrado en la base de datos")
                return None
                
            # 3. Obtener el usuario usando UserService
            user = await UserService.get_user_by_id(user_id)
            if not user:
                print(f"Usuario no encontrado para el ID: {user_id}")
                return None
                
            # 4. Verificar si el usuario está activo
            if not user.get("is_active", True):
                print(f"Usuario inactivo: {user_id}")
                return None
                
            # 5. Asegurar que el ID sea un string
            if "_id" in user:
                user["id"] = str(user["_id"])
            
            print(f"Token válido para el usuario: {user_id}")
            return user
            
        except Exception as e:
            print(f"Error inesperado en decode_access_token: {str(e)}")
            return None
            
    async def get_current_user(self, token: str) -> Optional[UserOut]:
        """Obtiene el usuario actual a partir del token."""
        user_data = await self.decode_access_token(token)
        if not user_data:
            return None
        return UserOut.model_validate(user_data)

    # --- MÉTODOS PRIVADOS ---
    
    async def _save_token(self, user_id: str, token: str) -> None:
        """
        Guarda el token en la BD con TTL.
        
        Args:
            user_id: ID del usuario
            token: Token JWT generado
        """
        try:
            # Crear documento del token
            expiry_date = datetime.now(timezone.utc) + timedelta(days=TOKEN_DB_EXPIRE_DAYS)
            token_doc = {
                "user_id": user_id,
                "token": token,
                "created_at": datetime.now(timezone.utc),
                "expire_at": expiry_date
            }
            
            # Insertar en la colección de tokens
            await db[TOKEN_COLLECTION].insert_one(token_doc)
            
        except Exception as e:
            # Registrar el error pero no fallar la operación
            print(f"Error al guardar el token en la BD: {str(e)}")
            # Podrías querer implementar un sistema de logging aquí
            pass

    # --- OPERACIONES DE AUTENTICACIÓN ---

    async def register_user(self, user_data: UserCreate) -> tuple[dict, str]:
        """Registra un nuevo usuario en la BD y devuelve el usuario con su token."""
        # Crear el usuario usando UserService
        try:
            # Verificaciones ya están en UserService.create_user
            user_dict = user_data.dict()
            
            # Crear el usuario
            created_user = await UserService.create_user(user_data)
            
            # Generar token JWT
            token = self.create_access_token({"sub": created_user["id"]})
            
            # Guardar el token en la BD (para manejar TTL)
            await self._save_token(created_user["id"], token)
            
            return created_user, token
            
        except HTTPException as e:
            # Re-lanzar las excepciones HTTP
            raise e
        except Exception as e:
            # Cualquier otro error
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error al registrar el usuario: {str(e)}"
            )

    async def login_user(self, login_data: UserLogin) -> tuple[dict, str]:
        """
        Autentica un usuario y devuelve el usuario con su token JWT.
        
        Args:
            login_data: Datos de inicio de sesión (email y contraseña)
            
        Returns:
            tuple[dict, str]: Tupla con los datos del usuario y el token JWT
            
        Raises:
            HTTPException: Si las credenciales son inválidas o el usuario está inactivo
        """
        try:
            # Buscar usuario por email usando UserService
            user = await UserService.get_user_by_email(login_data.email)
            
            # Verificar si el usuario existe y tiene contraseña
            if not user or 'password' not in user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Credenciales inválidas",
                    headers={"WWW-Authenticate": "Bearer"}
                )
            
            # Verificar la contraseña
            if not self.verify_password(login_data.password, user['password']):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Credenciales inválidas",
                    headers={"WWW-Authenticate": "Bearer"}
                )
                
            # Verificar si el usuario está activo
            if not user.get('is_active', True):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Usuario inactivo"
                )
            
            # Obtener el ID del usuario (manejar tanto _id como id)
            user_id = str(user.get("_id", "")) if "_id" in user else str(user.get("id", ""))
            
            if not user_id:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Error al procesar el usuario"
                )
            
            # Obtener nombre de usuario o generarlo del email
            username = user.get("username", user.get("email", "").split("@")[0])
            
            # Generar token JWT con los datos del usuario
            token_data = {
                "sub": user_id,
                "email": user.get("email", ""),
                "role": user.get("role", "user"),
                "username": username
            }
            
            token = self.create_access_token(token_data)
            
            # Guardar el token en la BD (para manejar TTL)
            await self._save_token(user_id, token)
            
            # Formatear el usuario para la respuesta
            formatted_user = {
                "id": user_id,
                "email": user.get("email", ""),
                "username": username,
                "role": user.get("role", "user"),
                "is_active": user.get("is_active", True),
                "created_at": user.get("created_at", datetime.now(timezone.utc).isoformat())
            }
            
            # Validar contra el esquema UserOut
            from app.schemas.user import UserOut
            user_out = UserOut.model_validate(formatted_user)
            
            return user_out.dict(), token
            
        except HTTPException:
            # Re-lanzar las excepciones HTTP que ya manejamos
            raise
            
        except Exception as e:
            # Capturar cualquier otro error inesperado
            print(f"Error en login_user: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error al iniciar sesión"
            )

    # --- OPERACIONES DE USUARIO ---
    
    async def get_user_by_id(self, user_id: str) -> Optional[dict]:
        """Busca un usuario por ID."""
        return await UserService.get_user_by_id(user_id)
        
    async def get_user_by_email(self, email: str) -> Optional[dict]:
        """Busca un usuario por email."""
        return await UserService.get_user_by_email(email)

    async def update_user(self, user_id: str, user_data: UserUpdate, current_user: dict) -> Optional[dict]:
        """
        Actualiza un usuario existente.
        
        Args:
            user_id: ID del usuario a actualizar
            user_data: Datos a actualizar
            current_user: Usuario actual que realiza la acción
            
        Returns:
            dict: Datos del usuario actualizado
            
        Raises:
            HTTPException: Si el usuario no tiene permisos o no se encuentra
        """
        # Verificar si el usuario existe
        user = await UserService.get_user_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuario no encontrado"
            )
            
        # Verificar permisos
        is_admin = current_user.get('role') == ROLE_ADMIN
        is_own_profile = str(user.get('_id', '')) == current_user.get('id', '')
        
        if not (is_admin or is_own_profile):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para actualizar este usuario"
            )
            
        # Preparar datos de actualización
        update_data = user_data.dict(exclude_unset=True)
        
        # Si se está actualizando la contraseña, hashearla
        if "password" in update_data:
            update_data["hashed_password"] = self.get_password_hash(update_data.pop("password"))
            
        # Si no es admin, no puede cambiar el rol ni el estado
        if not is_admin:
            update_data.pop("role", None)
            update_data.pop("is_active", None)
            
        # Actualizar el usuario usando UserService
        updated_user = await UserService.update_user(
            user_id=user_id,
            user_data=UserUpdate(**update_data),
            current_user=current_user
        )
        
        if not updated_user:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error al actualizar el usuario"
            )
            
        return updated_user