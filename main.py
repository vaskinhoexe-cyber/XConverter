import os, shutil, subprocess, tempfile, uuid
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

APP_DIR = Path(__file__).resolve().parent
TMP_DIR = Path(tempfile.gettempdir()) / "x_audio_converter"
TMP_DIR.mkdir(exist_ok=True)
MAX_UPLOAD = 100 * 1024 * 1024
MAX_OUTPUT = 20 * 1024 * 1024

app = FastAPI(title="X AUDIO CONVERTER")
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")

@app.get("/")
def home():
    return FileResponse(APP_DIR / "static" / "index.html")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/convert")
async def convert(
    file: UploadFile = File(...),
    speed: float = Form(1.0),
    gain: float = Form(0.0)
):
    if not 1.0 <= speed <= 2.7:
        raise HTTPException(400, "La velocidad debe estar entre 1.0x y 2.7x.")
    if not -12 <= gain <= 6:
        raise HTTPException(400, "La ganancia debe estar entre -12 y +6 dB.")
    allowed = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac"}
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(400, "Formato no compatible.")
    job = uuid.uuid4().hex
    src = TMP_DIR / f"{job}{suffix}"
    out = TMP_DIR / f"{job}.ogg"
    try:
        size = 0
        with src.open("wb") as f:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_UPLOAD:
                    raise HTTPException(413, "El archivo supera el límite de 100 MB.")
                f.write(chunk)

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(src)],
            capture_output=True, text=True
        )
        if probe.returncode != 0:
            raise HTTPException(400, "No se pudo leer el archivo de audio.")
        duration = float(probe.stdout.strip())
        if duration <= 0:
            raise HTTPException(400, "Duración de audio no válida.")

        # Estimate a Vorbis bitrate that leaves room below the 20 MiB cap.
        bitrate = int(min(320, max(48, (MAX_OUTPUT * 8 / duration / 1000) * 0.90)))
        atempo = speed
        filters = []
        # FFmpeg atempo supports 0.5-2.0 per stage; chain factors for range up to 2.7.
        while atempo > 2.0:
            filters.append("atempo=2.0")
            atempo /= 2.0
        filters.append(f"atempo={atempo:.5f}")
        filters.append(f"volume={gain:.2f}dB")
        cmd = ["ffmpeg", "-y", "-i", str(src), "-vn", "-filter:a", ",".join(filters),
               "-c:a", "libvorbis", "-b:a", f"{bitrate}k", str(out)]
        run = subprocess.run(cmd, capture_output=True, text=True)
        if run.returncode != 0 or not out.exists():
            raise HTTPException(500, "Falló la conversión. Revisá que el audio sea válido.")
        if out.stat().st_size > MAX_OUTPUT:
            # Retry at a lower bitrate to respect the requested output size.
            bitrate = max(32, int(bitrate * MAX_OUTPUT / out.stat().st_size * 0.92))
            cmd[cmd.index("-b:a") + 1] = f"{bitrate}k"
            run = subprocess.run(cmd, capture_output=True, text=True)
        if run.returncode != 0 or not out.exists() or out.stat().st_size > MAX_OUTPUT:
            raise HTTPException(500, "No se pudo generar un OGG de menos de 20 MB.")
        return FileResponse(out, media_type="audio/ogg", filename="X_Audio_Converter.ogg")
    finally:
        await file.close()
        # Keep output available until response streaming completes; cleanup is handled on next requests.
        try:
            src.unlink(missing_ok=True)
        except Exception:
            pass