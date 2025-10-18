from fastapi import APIRouter, UploadFile, File, HTTPException, status, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from starlette.exceptions import HTTPException as StarletteHTTPException
import cv2
import numpy as np
import io
import pytesseract
import spacy
import fitz  # PyMuPDF
import os
import tempfile
from typing import Dict, Any, Optional
import logging
from pathlib import Path

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Inicializar el router
router = APIRouter(
    prefix="/api/v1/documents",
    tags=["Document Processing"],
    responses={404: {"description": "Not found"}},
)

# Configuración de Tesseract
try:
    # En Linux (Railway), Tesseract está en el PATH por defecto
    # En Windows, intenta usar la ruta local
    if os.name == 'nt':  # Windows
        pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    # En Linux (Railway), no es necesario configurar la ruta
    logger.info("Tesseract configurado correctamente")
except Exception as e:
    logger.error(f"Error al configurar Tesseract: {e}")
    pytesseract = None

# Cargar modelos de spaCy
try:
    nlp_en = spacy.load("en_core_web_sm")
    nlp_es = spacy.load("es_core_news_sm")
except Exception as e:
    logger.error(f"Error al cargar modelos de spaCy: {e}")
    nlp_en = nlp_es = None

# Funciones de utilidad

def process_image_for_ocr(image: np.ndarray) -> np.ndarray:
    """Procesa una imagen para mejorar la extracción de texto."""
    # Convertir a escala de grises
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Ajustar contraste y brillo
    alpha = 1.2  # Contraste (>1 aumenta contraste)
    beta = -15   # Brillo (0 sin cambio)
    gray_contrast = cv2.convertScaleAbs(gray, alpha=alpha, beta=beta)
    
    # Aplicar filtro de nitidez
    sharpen_kernel = np.array([
        [0, -1, 0],
        [-1, 5, -1],
        [0, -1, 0]
    ])
    sharpened = cv2.filter2D(gray_contrast, -1, sharpen_kernel)
    
    # Aplicar umbral adaptativo
    return cv2.adaptiveThreshold(
        sharpened, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 31, 2
    )

async def extract_text_from_image(content: bytes, language: str = "eng") -> str:
    """Extrae texto de una imagen usando Tesseract OCR."""
    try:
        np_array = np.frombuffer(content, np.uint8)
        img = cv2.imdecode(np_array, cv2.IMREAD_COLOR)
        processed_img = process_image_for_ocr(img)
        return pytesseract.image_to_string(processed_img, lang=language).strip()
    except Exception as e:
        logger.error(f"Error en extracción de texto: {e}")
        return ""

async def extract_text_from_pdf(content: bytes) -> str:
    """Extrae texto de un archivo PDF."""
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as temp_file:
            temp_file.write(content)
            temp_path = temp_file.name
        
        text = ""
        with fitz.open(temp_path) as doc:
            for page in doc:
                text += page.get_text("text") + "\n"
        
        os.unlink(temp_path)
        return text.strip()
    except Exception as e:
        logger.error(f"Error al procesar PDF: {e}")
        return ""

def extract_entities(text: str, language: str = "es") -> list:
    """Extrae entidades nombradas del texto usando spaCy."""
    if not text:
        return []
    
    nlp = nlp_es if language == "es" else nlp_en
    if not nlp:
        return []
    
    doc = nlp(text)
    return [{"texto": ent.text, "tipo": ent.label_} for ent in doc.ents]

# Endpoints

@router.post("/clean-image/", response_class=StreamingResponse)
async def clean_image(file: UploadFile = File(...)):
    """
    Procesa una imagen para mejorarla y limpiarla.
    
    Parámetros:
    - file: Archivo de imagen a procesar (PNG, JPG, JPEG, BMP, TIFF)
    
    Retorna:
    - Imagen procesada en formato PNG
    """
    if not file.content_type.startswith('image/'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo proporcionado no es una imagen válida"
        )
    
    content = await file.read()
    img = await process_image_content(content)
    
    # Mejorar la imagen
    enhanced = process_image_for_ocr(img)
    
    # Convertir a PNG en memoria
    _, buffer = cv2.imencode('.png', enhanced)
    return StreamingResponse(
        io.BytesIO(buffer.tobytes()),
        media_type="image/png",
        headers={"Content-Disposition": f"attachment; filename=cleaned_{file.filename}"}
    )

@router.post("/extract-text/")
async def extract_text(
    file: UploadFile = File(...),
    language: str = "eng"
):
    """
    Extrae texto de una imagen o PDF.
    
    Parámetros:
    - file: Archivo de imagen o PDF
    - language: Idioma para el OCR (por defecto: 'eng')
    
    Retorna:
    - JSON con el texto extraído y metadatos
    """
    if not pytesseract:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio de OCR no disponible"
        )
    
    content = await file.read()
    filename = file.filename.lower()
    
    if filename.endswith('.pdf'):
        text = await extract_text_from_pdf(content)
    else:
        text = await extract_text_from_image(content, language)
    
    return {
        "filename": file.filename,
        "text": text or "No se detectó texto",
        "language": language,
        "character_count": len(text)
    }

@router.post("/analyze-document/")
async def analyze_document(
    file: UploadFile = File(...),
    language: str = "es",
    ocr_language: str = "eng"
):
    """
    Procesa un documento (imagen o PDF), extrae texto y analiza entidades.
    
    Parámetros:
    - file: Archivo a procesar (imagen o PDF)
    - language: Idioma para el análisis de entidades ('es' o 'en')
    - ocr_language: Idioma para el reconocimiento de texto ('eng', 'spa', etc.)
    
    Retorna:
    - JSON con el texto extraído, entidades y metadatos
    """
    if not pytesseract or not nlp_es or not nlp_en:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio de procesamiento no disponible"
        )
    
    # Extraer texto
    text_data = await extract_text(file, ocr_language)
    text = text_data["text"]
    
    # Extraer entidades
    entities = extract_entities(text, language)
    
    return {
        **text_data,
        "entities": entities,
        "entity_count": len(entities)
    }

@router.post("/process-file/")
async def process_file(
    file: UploadFile = File(...),
    language: str = "es",
    ocr_language: str = "eng"
):
    """
    Endpoint unificado para procesar cualquier tipo de archivo (imagen o PDF).
    
    Parámetros:
    - file: Archivo a procesar (imagen o PDF)
    - language: Idioma para el análisis de entidades ('es' o 'en')
    - ocr_language: Idioma para el reconocimiento de texto ('eng', 'spa', etc.)
    
    Retorna:
    - JSON con el texto extraído, entidades y metadatos
    """
    return await analyze_document(file, language, ocr_language)

async def process_image_content(content: bytes) -> np.ndarray:
    """Convierte el contenido binario a una imagen OpenCV."""
    try:
        np_array = np.frombuffer(content, np.uint8)
        return cv2.imdecode(np_array, cv2.IMREAD_COLOR)
    except Exception as e:
        logger.error(f"Error al procesar la imagen: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se pudo procesar la imagen proporcionada"
        )

def enhance_image(image: np.ndarray) -> np.ndarray:
    """Mejora la calidad de la imagen para OCR."""
    # Convertir a escala de grises
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Ajustar contraste y brillo
    gray_contrast = cv2.convertScaleAbs(gray, alpha=1.2, beta=-15)
    
    # Aplicar filtro de nitidez
    sharpen_kernel = np.array([
        [0, -1, 0],
        [-1, 5, -1],
        [0, -1, 0]
    ])
    sharpened = cv2.filter2D(gray_contrast, -1, sharpen_kernel)
    
    # Aplicar umbral adaptativo
    return cv2.adaptiveThreshold(
        sharpened, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 31, 2
    )

@router.post("/clean-image/")
async def clean_image(file: UploadFile = File(...)):
    """
    Procesa una imagen para mejorarla y limpiarla.
    
    Parámetros:
    - file: Archivo de imagen a procesar
    
    Retorna:
    - Imagen procesada en formato PNG
    """
    if not file.content_type.startswith('image/'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo proporcionado no es una imagen válida"
        )
    
    content = await file.read()
    img = await process_image_content(content)
    
    # Mejorar la imagen
    enhanced = enhance_image(img)
    
    # Convertir a PNG en memoria
    _, buffer = cv2.imencode('.png', enhanced)
    return StreamingResponse(
        io.BytesIO(buffer.tobytes()),
        media_type="image/png",
        headers={"Content-Disposition": f"attachment; filename=cleaned_{file.filename}"}
    )

@router.post("/extract-text/")
async def extract_text(
    file: UploadFile = File(...),
    language: str = "eng"
):
    """
    Extrae texto de una imagen usando OCR.
    
    Parámetros:
    - file: Archivo de imagen del cual extraer texto
    - language: Idioma para el reconocimiento (por defecto: 'eng')
    
    Retorna:
    - JSON con el texto extraído y metadatos
    """
    if not pytesseract:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio de OCR no disponible"
        )
    
    content = await file.read()
    img = await process_image_content(content)
    
    # Mejorar la imagen para OCR
    enhanced = enhance_image(img)
    
    # Extraer texto
    try:
        text = pytesseract.image_to_string(enhanced, lang=language).strip()
    except Exception as e:
        logger.error(f"Error en OCR: {e}")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No se pudo procesar el texto en la imagen"
        )
    
    return {
        "filename": file.filename,
        "text": text or "No se detectó texto en la imagen",
        "language": language,
        "character_count": len(text)
    }

@router.post("/analyze-document/")
async def analyze_document(
    file: UploadFile = File(...),
    language: str = "eng"
):
    """
    Procesa un documento, extrae texto y realiza análisis de entidades.
    
    Parámetros:
    - file: Archivo de imagen a analizar
    - language: Idioma para el reconocimiento (por defecto: 'eng')
    
    Retorna:
    - JSON con el texto extraído, entidades y metadatos
    """
    if not pytesseract or not nlp_es:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Servicio de procesamiento de lenguaje no disponible"
        )
    
    # Extraer texto
    text_data = await extract_text(file, language)
    text = text_data["text"]
    
    # Analizar entidades con spaCy
    doc = nlp_es(text)
    entities = [
        {"text": ent.text, "type": ent.label_, "start": ent.start_char, "end": ent.end_char}
        for ent in doc.ents
    ]
    
    return {
        **text_data,
        "entities": entities,
        "entity_count": len(entities)
    }

@router.post("/procesar_archivo/")
async def procesar_archivo(file: UploadFile = File(...)):
    try:
        if not file:
            return {"error": "No se proporcionó ningún archivo", "status": "error"}
            
        content = await file.read()
        if not content:
            return {"error": "El archivo está vacío", "status": "error"}
            
        filename = file.filename.lower()

        # Procesar PDF
        if filename.endswith(".pdf"):
            try:
                temp_path = f"temp_{filename}"
                with open(temp_path, "wb") as f:
                    f.write(content)

                doc_pdf = fitz.open(temp_path)
                texto_extraido = ""
                for pagina in doc_pdf:
                    texto_extraido += pagina.get_text("text") + "\n"
                doc_pdf.close()

                # Procesar con spaCy
                doc = nlp_es(texto_extraido)
                entidades = [{"texto": ent.text, "tipo": ent.label_} for ent in doc.ents]

                os.remove(temp_path)

                return {
                    "tipo_archivo": "PDF",
                    "texto_extraido": texto_extraido,
                    "entidades": entidades,
                    "status": "success"
                }

            except Exception as e:
                logger.error(f"Error al procesar PDF: {str(e)}")
                return {"error": "Error al procesar el archivo PDF", "status": "error"}

        # Procesar imagen
        elif filename.endswith((".png", ".jpg", ".jpeg", ".bmp", ".tiff")):
            try:
                np_array = np.frombuffer(content, np.uint8)
                img = cv2.imdecode(np_array, cv2.IMREAD_COLOR)
                
                if img is None:
                    return {"error": "No se pudo decodificar la imagen", "status": "error"}
                
                # Procesamiento de la imagen
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                alpha = 1.2
                beta = -15
                gray_contraste = cv2.convertScaleAbs(gray, alpha=alpha, beta=beta)
                
                # Aplicar filtro de nitidez
                kernel = np.array([
                    [0, -1, 0],
                    [-1, 5, -1],
                    [0, -1, 0]
                ])
                
                imagen_nitida = cv2.filter2D(gray_contraste, -1, kernel)
                
                # Extraer texto con Tesseract
                try:
                    texto_extraido = pytesseract.image_to_string(imagen_nitida, lang='spa')
                    
                    # Procesar con spaCy
                    doc = nlp_es(texto_extraido)
                    entidades = [{"texto": ent.text, "tipo": ent.label_} for ent in doc.ents]
                    
                    return {
                        "tipo_archivo": "Imagen",
                        "texto_extraido": texto_extraido,
                        "entidades": entidades,
                        "status": "success"
                    }
                    
                except Exception as e:
                    logger.error(f"Error en OCR: {str(e)}")
                    return {"error": "Error al procesar el texto en la imagen", "status": "error"}
                
            except Exception as e:
                logger.error(f"Error al procesar imagen: {str(e)}")
                return {"error": "Error al procesar la imagen", "status": "error"}
        else:
            return {"error": "Formato de archivo no soportado", "status": "error"}
            
    except Exception as e:
        logger.error(f"Error inesperado: {str(e)}")
        return {"error": "Error interno del servidor", "status": "error"}
