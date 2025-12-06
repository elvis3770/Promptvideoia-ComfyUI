@echo off
REM ============================================
REM Promptvideoia-ComfyUI - Instalación Automática
REM Optimizado para RTX 3060 12GB VRAM
REM ============================================

echo.
echo ========================================
echo   Promptvideoia-ComfyUI - Instalador
echo   Tiempo estimado: 15-20 minutos
echo ========================================
echo.

REM Verificar Python
echo [1/7] Verificando Python 3.10+...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python no encontrado. Descarga desde https://www.python.org/downloads/
    pause
    exit /b 1
)
echo ✓ Python instalado

REM Verificar FFmpeg
echo [2/7] Verificando FFmpeg...
ffmpeg -version >nul 2>&1
if %errorlevel% neq 0 (
    echo ADVERTENCIA: FFmpeg no encontrado. 
    echo Instálalo con: choco install ffmpeg
    echo O descarga desde: https://ffmpeg.org/download.html
    pause
)
echo ✓ FFmpeg instalado

REM Crear entorno virtual
echo [3/7] Creando entorno virtual Python...
if not exist "venv" (
    python -m venv venv
)
call venv\Scripts\activate.bat
echo ✓ Entorno virtual activado

REM Instalar dependencias Python
echo [4/7] Instalando dependencias Python...
pip install --upgrade pip
pip install -r requirements.txt
echo ✓ Dependencias instaladas

REM Descargar ComfyUI Portable
echo [5/7] Descargando ComfyUI Portable...
if not exist "ComfyUI" (
    echo Descargando ComfyUI desde GitHub...
    powershell -Command "Invoke-WebRequest -Uri 'https://github.com/comfyanonymous/ComfyUI/archive/refs/heads/master.zip' -OutFile 'ComfyUI.zip'"
    powershell -Command "Expand-Archive -Path 'ComfyUI.zip' -DestinationPath '.'"
    move ComfyUI-master ComfyUI
    del ComfyUI.zip
    
    REM Instalar dependencias de ComfyUI
    cd ComfyUI
    pip install -r requirements.txt
    cd ..
)
echo ✓ ComfyUI instalado

REM Descargar modelos Wan2.1 1.3B
echo [6/7] Descargando modelos Wan2.1 1.3B (fp16 ~6GB)...
echo Esto puede tomar 10-15 minutos según tu conexión...

if not exist "ComfyUI\models\checkpoints" mkdir "ComfyUI\models\checkpoints"
if not exist "ComfyUI\models\vae" mkdir "ComfyUI\models\vae"
if not exist "ComfyUI\models\clip" mkdir "ComfyUI\models\clip"

REM Descargar modelo principal Wan2.1 1.3B fp16
if not exist "ComfyUI\models\checkpoints\wan2.1_1.3b_fp16.safetensors" (
    echo Descargando Wan2.1 1.3B checkpoint...
    powershell -Command "& {Add-Type -AssemblyName System.Net.Http; $client = New-Object System.Net.Http.HttpClient; $client.Timeout = [System.TimeSpan]::FromMinutes(30); $response = $client.GetAsync('https://huggingface.co/Kijai/wan2.1_comfyui/resolve/main/wan2.1_1.3b_fp16.safetensors').Result; $stream = $response.Content.ReadAsStreamAsync().Result; $fileStream = [System.IO.File]::Create('ComfyUI\models\checkpoints\wan2.1_1.3b_fp16.safetensors'); $stream.CopyTo($fileStream); $fileStream.Close(); $stream.Close()}"
)

REM Descargar VAE
if not exist "ComfyUI\models\vae\wan2_vae_fp16.safetensors" (
    echo Descargando VAE...
    powershell -Command "& {Add-Type -AssemblyName System.Net.Http; $client = New-Object System.Net.Http.HttpClient; $client.Timeout = [System.TimeSpan]::FromMinutes(15); $response = $client.GetAsync('https://huggingface.co/Kijai/wan2.1_comfyui/resolve/main/wan2_vae_fp16.safetensors').Result; $stream = $response.Content.ReadAsStreamAsync().Result; $fileStream = [System.IO.File]::Create('ComfyUI\models\vae\wan2_vae_fp16.safetensors'); $stream.CopyTo($fileStream); $fileStream.Close(); $stream.Close()}"
)

echo ✓ Modelos descargados

REM Crear archivo .env si no existe
echo [7/7] Configurando variables de entorno...
if not exist ".env" (
    copy .env.example .env
    echo.
    echo ========================================
    echo   IMPORTANTE: Configura tu API Key
    echo ========================================
    echo.
    echo Edita el archivo .env y añade tu GEMINI_API_KEY
    echo Obtén una gratis en: https://aistudio.google.com/app/apikey
    echo.
)

REM Crear carpetas de output
if not exist "outputs" mkdir "outputs"
if not exist "outputs\clips" mkdir "outputs\clips"
if not exist "outputs\frames" mkdir "outputs\frames"

echo.
echo ========================================
echo   ✓ INSTALACIÓN COMPLETADA
echo ========================================
echo.
echo Próximos pasos:
echo 1. Edita .env y añade tu GEMINI_API_KEY
echo 2. Ejecuta: start_comfyui.bat
echo 3. En otra terminal: python api.py
echo 4. Prueba el demo: python demo_perfume.py
echo.
echo Documentación completa: README.md
echo.
pause
