from contextlib import asynccontextmanager
from fastapi import FastAPI

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield

app = FastAPI(
    title="API DE GESTION DE ESPACIOS DE TRABAJO",
    version = "1.0.0"
    )

@app.get("/health")
def healt_check():
    return {"status": "ok"}