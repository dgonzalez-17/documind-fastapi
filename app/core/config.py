from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Esto se cargará desde el archivo .env
    MONGO_URI: str = "mongodb://localhost:27017/hackathondb"
    SECRET_KEY: str = "SUPER_SECRET_KEY_PARA_TOKENS_JWT"
    ALGORITHM: str = "HS256"
    TESSERACT_CMD: str = "/usr/bin/tesseract" # Ajusta esto a tu instalación local

    class Config:
        env_file = ".env"
        extra = "ignore" 

settings = Settings()