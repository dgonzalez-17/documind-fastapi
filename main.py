from fastapi import FastAPI
from app.core.database import create_ttl_index
from app.api import auth, users, document_processing  # Importar los módulos de la API
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Talento Tech AI OCR/NLP API")

origins = [
    "http://localhost:5173",  # tu frontend local
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,          # dominios permitidos
    allow_credentials=True,
    allow_methods=["*"],            # permite todos los métodos (GET, POST, etc)
    allow_headers=["*"],            # permite todos los headers
)

@app.on_event("startup")
async def startup_db_event():
    # Inicializa el índice TTL de MongoDB para la tabla de tokens
    await create_ttl_index()

# Incluir los Routers (API Endpoints)
app.include_router(auth.router, tags=["Authentication"], prefix="/api/v1/auth")
app.include_router(users.router, tags=["Users"], prefix="/api/v1/users")
app.include_router(document_processing.router, tags=["Document Processing"])

@app.get("/")
async def root():
    return {"message": "AI Document Processing API is running."}

# Para ejecutar: uvicorn main:app --reload