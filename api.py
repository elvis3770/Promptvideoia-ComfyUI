"""
FastAPI Server - API REST para Promptvideoia-ComfyUI
"""
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import os
import asyncio
import logging
from dotenv import load_dotenv

from backend.core.orchestrator import ProductionOrchestrator

# Cargar variables de entorno
load_dotenv()

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Crear app FastAPI
app = FastAPI(
    title="Promptvideoia-ComfyUI API",
    description="API para generación de videos comerciales con ComfyUI + Wan2.1",
    version="1.0.0"
)


# Modelos Pydantic
class Scene(BaseModel):
    scene_id: Optional[int] = None
    name: Optional[str] = None
    description: str
    emotion: Optional[str] = "neutral"
    dialogue: Optional[str] = ""
    duration: Optional[int] = 6


class ProductInfo(BaseModel):
    name: str
    description: str


class BrandGuidelines(BaseModel):
    mood: str
    color_palette: List[str]
    lighting_style: str


class Subject(BaseModel):
    description: str


class ProjectTemplate(BaseModel):
    product: ProductInfo
    brand_guidelines: Optional[BrandGuidelines] = None
    subject: Optional[Subject] = None
    duration: int = 45
    num_clips: int = 8
    scenes: List[Scene]


class GenerationResponse(BaseModel):
    status: str
    project_id: str
    project_name: str
    final_video_path: str
    clips: List[str]
    total_duration: float
    file_size_mb: float
    num_scenes: int
    timestamp: str


# Endpoints
@app.get("/")
async def root():
    """Health check"""
    return {
        "status": "online",
        "service": "Promptvideoia-ComfyUI API",
        "version": "1.0.0"
    }


@app.post("/api/generate", response_model=GenerationResponse)
async def generate_commercial(project: ProjectTemplate):
    """
    Generar video comercial completo
    
    Args:
        project: Template del proyecto con escenas
        
    Returns:
        Información del video generado
    """
    try:
        # Verificar API key
        gemini_api_key = os.getenv("GEMINI_API_KEY")
        if not gemini_api_key or gemini_api_key == "your_gemini_api_key_here":
            raise HTTPException(
                status_code=500,
                detail="GEMINI_API_KEY no configurada en .env"
            )
        
        # Crear orchestrator
        comfyui_url = os.getenv("COMFYUI_URL", "http://localhost:8188")
        fixed_seed = int(os.getenv("FIXED_SEED", "42"))
        i2v_weight = float(os.getenv("I2V_WEIGHT", "0.97"))
        
        orchestrator = ProductionOrchestrator(
            gemini_api_key=gemini_api_key,
            comfyui_url=comfyui_url,
            use_local_gemini=False,
            fixed_seed=fixed_seed,
            i2v_weight=i2v_weight
        )
        
        # Generar video
        logger.info(f"Iniciando generación de: {project.product.name}")
        result = await orchestrator.produce_commercial(
            project_template=project.dict(),
            output_dir="./outputs",
            auto_mode=True
        )
        
        return GenerationResponse(**result)
        
    except ConnectionError as e:
        raise HTTPException(
            status_code=503,
            detail=f"ComfyUI server no disponible: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error generando video: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error: {str(e)}"
        )


@app.get("/api/video/{project_id}")
async def get_video(project_id: str):
    """
    Descargar video generado
    
    Args:
        project_id: ID del proyecto
        
    Returns:
        Archivo de video
    """
    # Buscar video en outputs
    outputs_dir = "./outputs"
    for filename in os.listdir(outputs_dir):
        if project_id in filename and filename.endswith("_final.mp4"):
            video_path = os.path.join(outputs_dir, filename)
            return FileResponse(
                video_path,
                media_type="video/mp4",
                filename=filename
            )
    
    raise HTTPException(status_code=404, detail="Video no encontrado")


@app.get("/api/status/comfyui")
async def check_comfyui():
    """Verificar estado de ComfyUI server"""
    from backend.core.comfyui_client import ComfyUIClient
    
    comfyui_url = os.getenv("COMFYUI_URL", "http://localhost:8188")
    client = ComfyUIClient(base_url=comfyui_url)
    
    is_available = client.check_server()
    
    return {
        "comfyui_url": comfyui_url,
        "status": "online" if is_available else "offline",
        "available": is_available
    }


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("PORT", "8000"))
    
    print(f"""
╔══════════════════════════════════════════════════════════╗
║  Promptvideoia-ComfyUI API Server                       ║
║  Puerto: {port}                                            ║
║  Docs: http://localhost:{port}/docs                       ║
╚══════════════════════════════════════════════════════════╝
    """)
    
    uvicorn.run(app, host="0.0.0.0", port=port)
