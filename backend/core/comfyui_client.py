"""
ComfyUI Client - Cliente API para ComfyUI + Wan2.1
Maneja conexión WebSocket, generación T2V/I2V y extracción de frames
"""
import json
import urllib.request
import urllib.parse
import websocket
import uuid
import time
import os
from typing import Optional, Dict, Any
import cv2
import numpy as np
from PIL import Image


class ComfyUIClient:
    """Cliente para interactuar con ComfyUI API en localhost:8188"""
    
    def __init__(self, base_url: str = "http://localhost:8188"):
        """
        Inicializar cliente ComfyUI
        
        Args:
            base_url: URL base de ComfyUI (default: http://localhost:8188)
        """
        self.base_url = base_url
        self.ws_url = base_url.replace("http://", "ws://") + "/ws"
        self.client_id = str(uuid.uuid4())
        
    def load_workflow(self, workflow_path: str) -> Dict[str, Any]:
        """
        Cargar workflow JSON desde archivo
        
        Args:
            workflow_path: Ruta al archivo JSON del workflow
            
        Returns:
            Diccionario con el workflow
        """
        with open(workflow_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def queue_prompt(self, workflow: Dict[str, Any]) -> str:
        """
        Enviar workflow a la cola de ejecución
        
        Args:
            workflow: Diccionario del workflow
            
        Returns:
            prompt_id: ID del prompt en cola
        """
        data = {
            "prompt": workflow,
            "client_id": self.client_id
        }
        
        req = urllib.request.Request(f"{self.base_url}/prompt", 
                                     data=json.dumps(data).encode('utf-8'),
                                     headers={'Content-Type': 'application/json'})
        
        response = urllib.request.urlopen(req)
        result = json.loads(response.read())
        return result['prompt_id']
    
    def wait_for_completion(self, prompt_id: str, timeout: int = 600) -> Dict[str, Any]:
        """
        Esperar a que se complete la generación vía WebSocket
        
        Args:
            prompt_id: ID del prompt
            timeout: Tiempo máximo de espera en segundos
            
        Returns:
            Resultado de la ejecución
        """
        ws = websocket.WebSocket()
        ws.connect(f"{self.ws_url}?clientId={self.client_id}")
        
        start_time = time.time()
        
        try:
            while True:
                if time.time() - start_time > timeout:
                    raise TimeoutError(f"Generación excedió timeout de {timeout}s")
                
                out = ws.recv()
                if isinstance(out, str):
                    message = json.loads(out)
                    
                    # Progreso
                    if message['type'] == 'progress':
                        data = message['data']
                        print(f"⏳ Progreso: {data['value']}/{data['max']}")
                    
                    # Completado
                    elif message['type'] == 'executing':
                        data = message['data']
                        if data['node'] is None and data['prompt_id'] == prompt_id:
                            print("✅ Generación completada")
                            break
                            
        finally:
            ws.close()
        
        return self.get_output(prompt_id)
    
    def get_output(self, prompt_id: str) -> Dict[str, Any]:
        """
        Obtener resultados de un prompt completado
        
        Args:
            prompt_id: ID del prompt
            
        Returns:
            Diccionario con paths de archivos generados
        """
        req = urllib.request.Request(f"{self.base_url}/history/{prompt_id}")
        response = urllib.request.urlopen(req)
        history = json.loads(response.read())
        
        return history[prompt_id]
    
    def download_output(self, filename: str, subfolder: str = "", output_dir: str = "./outputs") -> str:
        """
        Descargar archivo generado
        
        Args:
            filename: Nombre del archivo
            subfolder: Subcarpeta en ComfyUI/output
            output_dir: Directorio local donde guardar
            
        Returns:
            Ruta local del archivo descargado
        """
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, filename)
        
        url_values = urllib.parse.urlencode({
            "filename": filename,
            "subfolder": subfolder,
            "type": "output"
        })
        
        url = f"{self.base_url}/view?{url_values}"
        
        with urllib.request.urlopen(url) as response:
            with open(output_path, 'wb') as out_file:
                out_file.write(response.read())
        
        return output_path
    
    async def generate_text_to_video(
        self,
        prompt: str,
        seed: int = 42,
        steps: int = 40,
        resolution: str = "480p",
        duration_frames: int = 48,
        workflow_path: str = "./workflows/wan21_t2v.json",
        output_dir: str = "./outputs/clips"
    ) -> str:
        """
        Generar video desde texto (T2V)
        
        Args:
            prompt: Descripción textual
            seed: Semilla para reproducibilidad
            steps: Pasos de inferencia (más = mejor calidad pero más lento)
            resolution: Resolución (480p, 720p)
            duration_frames: Duración en frames (48 = ~6s a 8fps)
            workflow_path: Ruta al workflow JSON de T2V
            output_dir: Directorio de salida
            
        Returns:
            Ruta local del video generado
        """
        print(f"🎬 Generando T2V: {prompt[:50]}...")
        
        # Cargar y modificar workflow
        workflow = self.load_workflow(workflow_path)
        
        # Inyectar parámetros (IDs de nodos específicos del workflow)
        # NOTA: Estos IDs dependen del workflow JSON específico
        workflow["6"]["inputs"]["text"] = prompt  # Nodo de prompt
        workflow["3"]["inputs"]["seed"] = seed    # Nodo de sampler
        workflow["3"]["inputs"]["steps"] = steps
        
        # Encolar y esperar
        prompt_id = self.queue_prompt(workflow)
        result = self.wait_for_completion(prompt_id)
        
        # Extraer archivo de salida
        outputs = result['outputs']
        for node_id in outputs:
            node_output = outputs[node_id]
            if 'videos' in node_output:
                video_info = node_output['videos'][0]
                filename = video_info['filename']
                subfolder = video_info.get('subfolder', '')
                
                # Descargar
                video_path = self.download_output(filename, subfolder, output_dir)
                print(f"✅ Video T2V guardado: {video_path}")
                return video_path
        
        raise Exception("No se encontró video en la salida del workflow")
    
    async def generate_image_to_video(
        self,
        prompt: str,
        reference_image_path: str,
        seed: int = 42,
        weight: float = 0.97,
        steps: int = 40,
        workflow_path: str = "./workflows/wan21_i2v_chain.json",
        output_dir: str = "./outputs/clips"
    ) -> str:
        """
        Generar video desde imagen de referencia (I2V) para continuidad
        
        Args:
            prompt: Descripción textual
            reference_image_path: Ruta a la imagen de referencia (último frame)
            seed: Semilla (debe ser la misma que T2V para consistencia)
            weight: Peso de la imagen de referencia (0.95-1.0 para alta continuidad)
            steps: Pasos de inferencia
            workflow_path: Ruta al workflow JSON de I2V
            output_dir: Directorio de salida
            
        Returns:
            Ruta local del video generado
        """
        print(f"🎬 Generando I2V con referencia: {os.path.basename(reference_image_path)}...")
        
        # Cargar workflow
        workflow = self.load_workflow(workflow_path)
        
        # Cargar imagen de referencia
        image = Image.open(reference_image_path)
        # Guardar temporalmente en directorio de ComfyUI input
        temp_input_path = f"./ComfyUI/input/ref_{uuid.uuid4().hex[:8]}.png"
        os.makedirs("./ComfyUI/input", exist_ok=True)
        image.save(temp_input_path)
        
        # Inyectar parámetros
        workflow["6"]["inputs"]["text"] = prompt
        workflow["3"]["inputs"]["seed"] = seed
        workflow["3"]["inputs"]["steps"] = steps
        workflow["10"]["inputs"]["image"] = os.path.basename(temp_input_path)  # Nodo LoadImage
        workflow["11"]["inputs"]["strength"] = weight  # Nodo de fuerza I2V
        
        # Encolar y esperar
        prompt_id = self.queue_prompt(workflow)
        result = self.wait_for_completion(prompt_id)
        
        # Extraer archivo
        outputs = result['outputs']
        for node_id in outputs:
            node_output = outputs[node_id]
            if 'videos' in node_output:
                video_info = node_output['videos'][0]
                filename = video_info['filename']
                subfolder = video_info.get('subfolder', '')
                
                video_path = self.download_output(filename, subfolder, output_dir)
                
                # Limpiar imagen temporal
                if os.path.exists(temp_input_path):
                    os.remove(temp_input_path)
                
                print(f"✅ Video I2V guardado: {video_path}")
                return video_path
        
        raise Exception("No se encontró video en la salida I2V")
    
    def extract_last_frame(self, video_path: str, output_path: Optional[str] = None) -> str:
        """
        Extraer el último frame de un video usando OpenCV
        
        Args:
            video_path: Ruta al video
            output_path: Ruta de salida para el frame (opcional)
            
        Returns:
            Ruta del frame extraído
        """
        if output_path is None:
            base = os.path.splitext(video_path)[0]
            output_path = f"{base}_last_frame.png"
        
        # Leer video
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            raise Exception(f"No se pudo abrir video: {video_path}")
        
        # Ir al último frame
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.set(cv2.CAP_PROP_POS_FRAMES, total_frames - 1)
        
        ret, frame = cap.read()
        cap.release()
        
        if not ret:
            raise Exception(f"No se pudo leer último frame de: {video_path}")
        
        # Guardar como PNG
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        cv2.imwrite(output_path, frame)
        
        print(f"📸 Frame extraído: {output_path}")
        return output_path
    
    def check_server(self) -> bool:
        """
        Verificar si el servidor ComfyUI está corriendo
        
        Returns:
            True si está disponible, False si no
        """
        try:
            req = urllib.request.Request(f"{self.base_url}/system_stats")
            urllib.request.urlopen(req, timeout=5)
            return True
        except Exception as e:
            print(f"❌ ComfyUI no disponible: {e}")
            return False
