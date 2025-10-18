from pydantic import BaseModel, Field
from typing import Optional, List, Dict
from app.schemas.user import MongoBaseSchema
from datetime import datetime

# Esquema para la Petición de Subida (solo se necesita el archivo en el Router)
class DocumentUploadStatus(MongoBaseSchema):
    # Esquema para la respuesta inicial después de la subida
    id: Optional[str] = Field(None, alias="_id")
    filename: str
    status: str
    created_at: datetime
    
# Esquema para el Resultado de IA (Resultado final del procesamiento)
class IAResult(MongoBaseSchema):
    extracted_text: str
    keywords: List[str]
    entities: List[Dict]
    
# Esquema completo para el historial (lo que ve el administrador)
class DocumentOut(DocumentUploadStatus):
    # Hereda de DocumentUploadStatus
    user_id: str
    uploaded_path: str # Excluible para usuarios normales por seguridad
    extracted_text: Optional[str] = None
    keywords: Optional[List[str]] = None
    processed_at: Optional[datetime] = None

# Esquema para el Endpoint de Resultados
class DocumentResultOut(DocumentUploadStatus):
    # Este es el esquema de salida cuando un usuario consulta su resultado
    extracted_text: Optional[str] = None
    keywords: Optional[List[str]] = None
    # No incluimos entities por simplicidad en el MVP