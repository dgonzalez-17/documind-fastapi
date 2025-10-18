from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from app.models.user import ROLE_NORMAL, ROLE_ADMIN

# BaseSchema para la configuración de Pydantic (necesario para MongoDB)
class MongoBaseSchema(BaseModel):
    class Config:
        # Permite mapear el campo '_id' de MongoDB a 'id' para la salida
        from_attributes = True 
        populate_by_name = True
        json_encoders = {datetime: lambda dt: dt.isoformat()}

# --- Esquemas de AUTENTICACIÓN ---
class UserLogin(BaseModel):
    email: EmailStr
    password: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "usuario@ejemplo.com",
                "password": "contraseña123"
            }
        }

# --- Esquemas de USUARIO ---
class UserCreate(UserLogin):
    # Hereda de UserLogin (email, password)
    username: str
    role: Optional[str] = ROLE_NORMAL # Por defecto es normal
    is_active: Optional[bool] = True
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "usuario@ejemplo.com",
                "password": "contraseña123",
                "username": "nombredeusuario"
            }
        }

class UserOut(MongoBaseSchema):
    # Esquema para la salida (lo que ve el cliente)
    id: Optional[str] = None # Usamos Optional para el ID antes de la inserción
    email: EmailStr
    username: str
    role: str
    is_active: bool
    created_at: datetime

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut # Incluimos la info del usuario

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "email": "nuevo@email.com",
                "username": "nuevonombre",
                "password": "nuevacontraseña"
            }
        }
