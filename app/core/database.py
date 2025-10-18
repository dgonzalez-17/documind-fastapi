from motor.motor_asyncio import AsyncIOMotorClient
from app.core.config import settings

# Inicialización del cliente de MongoDB
client = AsyncIOMotorClient(settings.MONGO_URI)
db = client.get_database() # Obtiene la base de datos por defecto del URI

# Nombres de las colecciones
USER_COLLECTION = "users"
TOKEN_COLLECTION = "tokens"
DOCUMENTS_COLLECTION = "processed_documents"

async def create_ttl_index():
    """Crea el índice TTL en la colección de tokens para auto-expiración."""
    await db[TOKEN_COLLECTION].create_index(
        "expiry_date", 
        expireAfterSeconds=0
    )
    print("Índice TTL de tokens creado.")

# La función se llamará al inicio de la app en main.py