@echo off
REM Lanzar ComfyUI en puerto 8188
echo Iniciando ComfyUI en puerto 8188...
cd ComfyUI
python main.py --listen 0.0.0.0 --port 8188 --preview-method auto
