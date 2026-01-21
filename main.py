from fastapi import FastAPI, UploadFile, File
from fastapi.responses import FileResponse, HTMLResponse
from pdf2docx import Converter
import os, uuid, threading

app = FastAPI()

# --- Direktori ---
BASE = os.path.dirname(os.path.abspath(__file__))
UPLOAD = os.path.join(BASE, "uploads")
OUTPUT = os.path.join(BASE, "outputs")
TEMPLATE = os.path.join(BASE, "templates", "index.html")

os.makedirs(UPLOAD, exist_ok=True)
os.makedirs(OUTPUT, exist_ok=True)
os.makedirs(os.path.join(BASE, "templates"), exist_ok=True)

# --- Task Status Dictionary ---
tasks = {}

# --- Fungsi Convert PDF ke Word ---
def convert_pdf(task_id: str, input_path: str, output_path: str):
    try:
        tasks[task_id]["status"] = "processing"
        cv = Converter(input_path)
        cv.convert(output_path)
        cv.close()
        tasks[task_id]["status"] = "done"
    except Exception as e:
        tasks[task_id]["status"] = "error"
        tasks[task_id]["error"] = str(e)

# --- Endpoint Root (Menampilkan HTML Upload) ---
@app.get("/", response_class=HTMLResponse)
def index():
    if os.path.exists(TEMPLATE):
        with open(TEMPLATE, "r", encoding="utf-8") as f:
            return f.read()
    return "<h2>Index page not found. Please buat file templates/index.html</h2>"

# --- Endpoint Upload PDF ---
@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    task_id = str(uuid.uuid4())
    original_name = file.filename
    # simpan file PDF
    input_path = os.path.join(UPLOAD, f"{task_id}.pdf")
    with open(input_path, "wb") as f:
        f.write(await file.read())

    # simpan info original filename
    tasks[task_id] = {"status": "queued", "original_name": original_name}

    # jalankan convert di background thread
    output_name = os.path.splitext(original_name)[0] + ".docx"
    output_path = os.path.join(OUTPUT, f"{task_id}.docx")
    tasks[task_id]["output_name"] = output_name

    threading.Thread(
        target=convert_pdf,
        args=(task_id, input_path, output_path),
        daemon=True
    ).start()

    return {"task_id": task_id}

@app.get("/status/{task_id}")
def status(task_id: str):
    return tasks.get(task_id, {"status": "not_found"})

@app.get("/download/{task_id}")
def download(task_id: str):
    task = tasks.get(task_id)
    if not task or task.get("status") != "done":
        return {"error": "file not ready"}

    path = os.path.join(OUTPUT, f"{task_id}.docx")
    filename = task.get("output_name", "result.docx")
    return FileResponse(
        path,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )