"""REST API around the calorie logic.  Run:  uvicorn calorie_app.api:app --reload
Then open http://127.0.0.1:8000/docs for the interactive API page."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from calorie_app import calc, db, vision

ROOT = Path(__file__).resolve().parent.parent
DB_FILE = ROOT / "data" / "foods.db"


@asynccontextmanager
async def lifespan(app):
    DB_FILE.parent.mkdir(exist_ok=True)
    conn = db.connect(str(DB_FILE))
    db.init_db(conn)          # create the table and seed foods on startup
    conn.close()
    yield


app = FastAPI(title="Calorie Detection API", version="0.3.0", lifespan=lifespan)


def get_conn():
    conn = db.connect(str(DB_FILE))
    try:
        yield conn            # one short-lived connection per request
    finally:
        conn.close()


class MealRequest(BaseModel):
    # Input validation: reject empty or oversized text before it reaches our code
    meal: str = Field(min_length=1, max_length=500, examples=["2 roti, 1 bowl dal, 100g paneer"])


class Item(BaseModel):
    food: str
    amount: str
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float


class Totals(BaseModel):
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float


class EstimateResponse(BaseModel):
    items: list[Item]
    totals: Totals
    unmatched: list[str]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/foods")
def list_foods(conn=Depends(get_conn)):
    return [dict(r) for r in db.all_foods(conn)]


@app.post("/estimate", response_model=EstimateResponse)
def estimate(req: MealRequest, conn=Depends(get_conn)):
    return calc.estimate(conn, req.meal)


class PhotoEstimateResponse(EstimateResponse):
    mode: str                      # "demo" or "anthropic": always tell the user which one produced this
    detected: list[vision.DetectedFood]


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/estimate-photo", response_model=PhotoEstimateResponse)
def estimate_photo(file: UploadFile = File(...), conn=Depends(get_conn)):
    data = file.file.read(vision.MAX_BYTES + 1)
    if not data:
        raise HTTPException(400, "The uploaded file is empty.")
    if len(data) > vision.MAX_BYTES:
        raise HTTPException(413, "Image is too large (max 5 MB).")
    real_type = vision.sniff_image_type(data)
    if real_type is None or real_type != file.content_type:
        raise HTTPException(415, "Please upload a JPEG, PNG or WebP image.")
    known = [r["name"] for r in db.all_foods(conn)]
    try:
        detected = vision.identify_foods(data, real_type, known)
    except vision.VisionError as e:
        raise HTTPException(502, str(e))
    entries = [(d.name, d.quantity, d.grams, d.name) for d in detected]
    result = calc.estimate_items(conn, entries)
    return {**result, "mode": vision.provider(), "detected": detected}
