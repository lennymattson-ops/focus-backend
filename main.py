from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.checkin_api import router as checkin_router

# The check-in is the whole loop: the AI reading, one step, and the
# Did it / Skipped answer (see app/checkin_api.py). Learning is stored in
# app/learned_interventions.json and app/step_feedback.json.

app = FastAPI()
app.include_router(checkin_router)

# ---------------------------------------------------------
# CORS
# ---------------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost",
        "http://127.0.0.1",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------
# Health Check
# ---------------------------------------------------------

@app.get("/")
def root():
    return {
        "message": "Focus Application Backend is running!"
    }