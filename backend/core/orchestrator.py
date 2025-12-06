"""
Production Orchestrator - Coordinador principal para producción comercial con ComfyUI
Adaptado para usar ComfyUI + Wan2.1 en lugar de Veo API
"""
import os
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid
import logging

from .prompt_engineer_agent import PromptEngineerAgent
from .comfyui_client import ComfyUIClient
from .video_assembler import VideoAssembler

logger = logging.getLogger(__name__)


class ProductionOrchestrator:
    """Orquestar el proceso completo de producción comercial con ComfyUI"""
    
    def __init__(
        self,
        gemini_api_key: str,
        comfyui_url: str = "http://localhost:8188",
        use_local_gemini: bool = False,
        webai_base_url: str = "http://localhost:6969/v1",
        fixed_seed: int = 42,
        i2v_weight: float = 0.97
    ):
        """
        Inicializar orchestrator con todos los componentes
        
        Args:
            gemini_api_key: API key de Gemini para prompt engineering
            comfyui_url: URL de ComfyUI server
            use_local_gemini: Usar WebAI local para Gemini
            webai_base_url: URL de WebAI server
            fixed_seed: Semilla fija para reproducibilidad
            i2v_weight: Peso de imagen de referencia en I2V (0.95-1.0)
        """
        self.gemini_api_key = gemini_api_key
        self.comfyui_url = comfyui_url
        self.fixed_seed = fixed_seed
        self.i2v_weight = i2v_weight
        
        # Inicializar componentes
        self.prompt_engineer = PromptEngineerAgent(
            api_key=gemini_api_key,
            model_name="gemini-2.0-flash-exp",
            target_video_model="wan-2.1",
            use_local=use_local_gemini,
            webai_base_url=webai_base_url
        )
        
        self.comfyui_client = ComfyUIClient(base_url=comfyui_url)
        self.video_assembler = VideoAssembler()
        
        # Verificar que ComfyUI esté corriendo
        if not self.comfyui_client.check_server():
            raise ConnectionError(
                f"ComfyUI server no disponible en {comfyui_url}. "
                f"Ejecuta 'start_comfyui.bat' primero."
            )
        
        logger.info(f"✅ Orchestrator inicializado correctamente")
        logger.info(f"   - ComfyUI: {comfyui_url}")
        logger.info(f"   - Semilla fija: {fixed_seed}")
        logger.info(f"   - Peso I2V: {i2v_weight}")
    
    async def produce_commercial(
        self,
        project_template: dict,
        output_dir: str = "./outputs",
        auto_mode: bool = True
    ) -> Dict[str, Any]:
        """
        Orquestar producción completa de comercial
        
        Args:
            project_template: Configuración completa del proyecto
            output_dir: Directorio de salida
            auto_mode: Si True, ejecutar automáticamente. Si False, esperar aprobación entre escenas
            
        Returns:
            Resultado de producción con path del video final y metadata
        """
        project_id = str(uuid.uuid4())[:8]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        project_name = f"{project_template.get('product', {}).get('name', 'commercial')}_{timestamp}"
        
        logger.info(f"🎬 Iniciando producción: {project_name}")
        logger.info(f"   - Proyecto ID: {project_id}")
        logger.info(f"   - Escenas: {len(project_template.get('scenes', []))}")
        
        # Crear directorios
        clips_dir = os.path.join(output_dir, "clips", project_id)
        frames_dir = os.path.join(output_dir, "frames", project_id)
        os.makedirs(clips_dir, exist_ok=True)
        os.makedirs(frames_dir, exist_ok=True)
        
        # Lista de clips generados
        generated_clips = []
        previous_clip_path = None
        previous_frame_path = None
        
        # Procesar cada escena
        scenes = project_template.get('scenes', [])
        for scene_idx, scene in enumerate(scenes):
            scene_id = scene_idx + 1
            logger.info(f"\n{'='*60}")
            logger.info(f"ESCENA {scene_id}/{len(scenes)}: {scene.get('name', f'Scene {scene_id}')}")
            logger.info(f"{'='*60}")
            
            # 1. Optimizar prompt con Gemini
            logger.info(f"📝 Optimizando prompt con Gemini 3.0 Pro...")
            user_input = {
                "action": scene.get("description", ""),
                "emotion": scene.get("emotion", "neutral"),
                "dialogue": scene.get("dialogue", "")
            }
            
            optimized = await self.prompt_engineer.refine_prompt(
                user_input=user_input,
                master_template=project_template,
                scene=scene
            )
            
            # Construir prompt final
            final_prompt = f"{optimized['optimized_action']}. {optimized['optimized_emotion']}."
            if optimized.get('optimized_dialogue'):
                final_prompt += f" {optimized['optimized_dialogue']}"
            
            # Agregar keywords técnicas
            keywords = " ".join(optimized.get('technical_keywords', []))
            if keywords:
                final_prompt += f" {keywords}"
            
            logger.info(f"✅ Prompt optimizado (confianza: {optimized.get('validation', {}).get('confidence_score', 0):.0%})")
            logger.info(f"   📋 {final_prompt[:100]}...")
            
            # 2. Generar clip
            if scene_idx == 0:
                # Primera escena: Text-to-Video
                clip_path = await self._generate_initial_clip(
                    prompt=final_prompt,
                    clips_dir=clips_dir,
                    scene_idx=scene_id
                )
            else:
                # Escenas siguientes: Image-to-Video con frame anterior
                clip_path = await self._generate_continuation_clip(
                    prompt=final_prompt,
                    reference_frame=previous_frame_path,
                    clips_dir=clips_dir,
                    scene_idx=scene_id
                )
            
            generated_clips.append(clip_path)
            previous_clip_path = clip_path
            
            # 3. Extraer último frame para siguiente escena
            if scene_idx < len(scenes) - 1:  # No extraer en última escena
                logger.info(f"📸 Extrayendo último frame para continuidad...")
                frame_output = os.path.join(frames_dir, f"scene_{scene_id:02d}_last_frame.png")
                previous_frame_path = self.comfyui_client.extract_last_frame(
                    video_path=clip_path,
                    output_path=frame_output
                )
            
            logger.info(f"✅ Escena {scene_id} completada: {os.path.basename(clip_path)}")
        
        # 4. Ensamblar video final
        logger.info(f"\n{'='*60}")
        logger.info(f"🎞️  ENSAMBLANDO VIDEO FINAL")
        logger.info(f"{'='*60}")
        
        final_output_path = os.path.join(output_dir, f"{project_name}_final.mp4")
        final_video = self.video_assembler.assemble(
            clips=generated_clips,
            output_path=final_output_path,
            add_transitions=True,
            transition_duration=0.1  # Transición corta para I2V seamless
        )
        
        # 5. Generar metadata
        video_info = self.video_assembler.get_video_info(final_video)
        
        result = {
            "status": "success",
            "project_id": project_id,
            "project_name": project_name,
            "final_video_path": final_video,
            "clips": generated_clips,
            "total_duration": video_info['duration'],
            "file_size_mb": video_info['size_bytes'] / (1024 * 1024),
            "num_scenes": len(scenes),
            "timestamp": timestamp,
            "metadata": {
                "comfyui_url": self.comfyui_url,
                "seed": self.fixed_seed,
                "i2v_weight": self.i2v_weight,
                "model": "wan-2.1-1.3b-fp16"
            }
        }
        
        logger.info(f"\n🎉 PRODUCCIÓN COMPLETADA")
        logger.info(f"   📹 Video final: {final_video}")
        logger.info(f"   ⏱️  Duración: {video_info['duration']:.1f}s")
        logger.info(f"   💾 Tamaño: {result['file_size_mb']:.1f} MB")
        
        return result
    
    async def _generate_initial_clip(
        self,
        prompt: str,
        clips_dir: str,
        scene_idx: int
    ) -> str:
        """
        Generar primer clip (Text-to-Video)
        
        Args:
            prompt: Prompt optimizado
            clips_dir: Directorio de salida para clips
            scene_idx: Índice de escena
            
        Returns:
            Path del clip generado
        """
        logger.info(f"🎬 Generando clip inicial (T2V)...")
        
        output_dir = os.path.join(clips_dir, f"scene_{scene_idx:02d}")
        os.makedirs(output_dir, exist_ok=True)
        
        clip_path = await self.comfyui_client.generate_text_to_video(
            prompt=prompt,
            seed=self.fixed_seed,
            steps=40,
            resolution="480p",
            duration_frames=48,  # ~6 segundos a 8fps
            output_dir=output_dir
        )
        
        logger.info(f"✅ Clip T2V generado: {clip_path}")
        return clip_path
    
    async def _generate_continuation_clip(
        self,
        prompt: str,
        reference_frame: str,
        clips_dir: str,
        scene_idx: int
    ) -> str:
        """
        Generar clip de continuación (Image-to-Video)
        
        Args:
            prompt: Prompt optimizado
            reference_frame: Path del frame de referencia (último frame del clip anterior)
            clips_dir: Directorio de salida
            scene_idx: Índice de escena
            
        Returns:
            Path del clip generado
        """
        logger.info(f"🎬 Generando clip de continuación (I2V)...")
        logger.info(f"   🖼️  Usando frame de referencia: {os.path.basename(reference_frame)}")
        
        output_dir = os.path.join(clips_dir, f"scene_{scene_idx:02d}")
        os.makedirs(output_dir, exist_ok=True)
        
        clip_path = await self.comfyui_client.generate_image_to_video(
            prompt=prompt,
            reference_image_path=reference_frame,
            seed=self.fixed_seed,  # Misma semilla que T2V para consistencia
            weight=self.i2v_weight,  # Alta continuidad
            steps=40,
            output_dir=output_dir
        )
        
        logger.info(f"✅ Clip I2V generado: {clip_path}")
        return clip_path
