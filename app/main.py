from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.routers import profile_router

app = FastAPI(
    title="API DE GESTION DE ESPACIOS DE TRABAJO",
    version = "1.0.0"
    )

app.include_router(profile_router.router)

@app.get("/health")
def healt_check():
    return {"status": "ok"}