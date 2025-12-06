"""
Demo Script - Generar video de perfume cyberpunk
Ejecutar después de iniciar ComfyUI (start_comfyui.bat)
"""
import asyncio
import json
import os
import sys
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

# Agregar backend al path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from backend.core.orchestrator import ProductionOrchestrator


async def main():
    """Ejecutar demo de perfume cyberpunk"""
    
    # Verificar API key
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key or gemini_api_key == "your_gemini_api_key_here":
        print("❌ ERROR: Configura tu GEMINI_API_KEY en el archivo .env")
        print("   Obtén una gratis en: https://aistudio.google.com/app/apikey")
        return
    
    # Cargar template del proyecto
    demo_path = os.path.join(os.path.dirname(__file__), "demos", "perfume_cyberpunk.json")
    with open(demo_path, 'r', encoding='utf-8') as f:
        project_template = json.load(f)
    
    print("🎬 Promptvideoia-ComfyUI - Demo Perfume Cyberpunk")
    print("="*60)
    print(f"Producto: {project_template['product']['name']}")
    print(f"Escenas: {len(project_template['scenes'])}")
    print(f"Duración estimada: {project_template['duration']}s")
    print("="*60)
    print()
    
    # Crear orchestrator
    comfyui_url = os.getenv("COMFYUI_URL", "http://localhost:8188")
    fixed_seed = int(os.getenv("FIXED_SEED", "42"))
    i2v_weight = float(os.getenv("I2V_WEIGHT", "0.97"))
    
    orchestrator = ProductionOrchestrator(
        gemini_api_key=gemini_api_key,
        comfyui_url=comfyui_url,
        use_local_gemini=False,  # Cambiar a True si usas WebAI local
        fixed_seed=fixed_seed,
        i2v_weight=i2v_weight
    )
    
    # Generar video
    print("🚀 Iniciando generación...")
    print(f"   Esto tomará aproximadamente 6-7 minutos en RTX 3060 12GB")
    print()
    
    result = await orchestrator.produce_commercial(
        project_template=project_template,
        output_dir="./outputs",
        auto_mode=True
    )
    
    print()
    print("="*60)
    print("✅ DEMO COMPLETADO")
    print("="*60)
    print(f"📹 Video final: {result['final_video_path']}")
    print(f"⏱️  Duración: {result['total_duration']:.1f}s")
    print(f"💾 Tamaño: {result['file_size_mb']:.1f} MB")
    print(f"🎞️  Clips generados: {result['num_scenes']}")
    print()
    print("🎉 ¡Listo! Abre el video para ver el resultado.")


if __name__ == "__main__":
    asyncio.run(main())
