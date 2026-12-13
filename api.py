
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pathlib import Path
import subprocess
import tempfile
import shutil

app = FastAPI(title="TranspoMusic HOMR API")

@app.get("/")
def home():
    return {"status": "HOMR API is running"}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/process")
async def process_score(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    extension = Path(file.filename or "").suffix.lower()

    if extension not in {".png", ".jpg", ".jpeg", ".pdf", ".tif", ".tiff"}:
        raise HTTPException(400, "Format non pris en charge.")

    folder = Path(tempfile.mkdtemp())
    input_path = folder / f"score{extension}"

    try:
        size = 0

        with input_path.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > 20 * 1024 * 1024:
                    raise HTTPException(413, "Fichier trop volumineux.")
                output.write(chunk)

        await file.close()

        result = subprocess.run(
            ["homr", str(input_path)],
            cwd=str(folder),
            capture_output=True,
            text=True,
            timeout=240
        )

        musicxml = input_path.with_suffix(".musicxml")

        if result.returncode != 0 or not musicxml.exists():
            raise HTTPException(
                500,
                "La reconnaissance de la partition a échoué."
            )

        background_tasks.add_task(
            shutil.rmtree, str(folder), ignore_errors=True
        )

        return FileResponse(
            musicxml,
            media_type="application/vnd.recordare.musicxml+xml",
            filename="partition.musicxml"
        )

    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Délai de reconnaissance dépassé.")

    finally:
        await file.close()
        if not background_tasks.tasks:
            shutil.rmtree(folder, ignore_errors=True)
