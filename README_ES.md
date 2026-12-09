# X AUDIO CONVERTER

Aplicación web para convertir archivos de audio a OGG, ajustar velocidad y ganancia, escuchar una vista previa y descargar el resultado.

## Formatos de entrada
MP3, WAV, M4A, FLAC, OGG y AAC.

## Límites
- Archivo de entrada: hasta 100 MB.
- Archivo OGG de salida: máximo 20 MiB.
- Velocidad: 1.0x a 2.7x.
- Ganancia: -12 dB a +6 dB.

## Ejecución
Requiere Python y FFmpeg instalados.

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Abrí http://127.0.0.1:8000

## Publicación
El archivo `render.yaml` contiene una configuración inicial para Render. Revisá los límites de uso y almacenamiento del servicio antes de publicar.