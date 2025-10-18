# DocuMind FastAPI

Este es el backend de la aplicación DocuMind, desarrollado con FastAPI.

## Configuración y Ejecución

Sigue estos pasos para configurar y ejecutar el proyecto en tu entorno local.

### Prerrequisitos

- Python 3.9 o superior

### 1. Crear Entorno Virtual

Para crear un entorno virtual y mantener las dependencias del proyecto aisladas, ejecuta el siguiente comando en la raíz del proyecto:

```bash
python -m venv venv
```

### 2. Activar el Entorno Virtual

Una vez creado, activa el entorno virtual:

**En Windows:**
```bash
.\venv\Scripts\activate
```

**En macOS/Linux:**
```bash
source venv/bin/activate
```

### 3. Instalar Dependencias

Con el entorno virtual activado, instala todas las dependencias necesarias que se encuentran en el archivo `requirements.txt`:

```bash
pip install -r requirements.txt
```

### 4. Iniciar la Aplicación

Finalmente, para iniciar el servidor de desarrollo de FastAPI, ejecuta el siguiente comando. `uvicorn` es un servidor ASGI que se utiliza para ejecutar aplicaciones FastAPI.

```bash
uvicorn main:app --reload
```

- `main`: Es el archivo `main.py`.
- `app`: Es el objeto de la aplicación FastAPI creado dentro de `main.py`.
- `--reload`: Hace que el servidor se reinicie automáticamente después de cambios en el código.

Una vez que el servidor esté en funcionamiento, podrás acceder a la API en [http://127.0.0.1:8000](http://127.0.0.1:8000).
