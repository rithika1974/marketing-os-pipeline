from fastapi import FastAPI
from app.models.database import engine, Base
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="MCOS AI Engine Backend")
from app.api import router
app.include_router(router, prefix="/api")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health_check():
    return {"status": "ok"}
