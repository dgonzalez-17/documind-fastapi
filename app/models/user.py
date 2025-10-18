from typing import Optional
from datetime import datetime, timezone

# Definimos los roles como constantes para evitar errores de tipeo
ROLE_ADMIN = "admin"
ROLE_NORMAL = "normal"

class User:
    def __init__(self,
                 email: str,
                 username: str,
                 hashed_password: str,
                 role: str = ROLE_NORMAL,
                 is_active: bool = True,
                 created_at: Optional[datetime] = None):
        self.email = email
        self.username = username
        self.hashed_password = hashed_password
        self.role = role
        self.is_active = is_active
        self.created_at = created_at or datetime.now(timezone.utc)

class Token:
    # Este modelo refleja la estructura de la colección 'tokens'
    # Utilizaremos un índice TTL en 'expiry_date'
    def __init__(self,
                 user_id: str, # Referencia al _id del usuario
                 access_token: str,
                 token_type: str = "bearer",
                 expiry_date: Optional[datetime] = None, # Será calculado en el servicio
                 created_at: Optional[datetime] = None):
        self.user_id = user_id
        self.access_token = access_token
        self.token_type = token_type
        self.expiry_date = expiry_date
        self.created_at = created_at or datetime.now(timezone.utc)
