from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.routers import profile_router, space_router, availability_router, reservation_router, space_image_router

# main de la API

app = FastAPI(
    title="API DE GESTION DE ESPACIOS DE TRABAJO",
    version = "1.0.0"
    )

app.include_router(profile_router.router)
app.include_router(space_router.router)
app.include_router(availability_router.router)
app.include_router(reservation_router.router)
app.include_router(space_image_router.router)

@app.get("/health")
def healt_check():
    return {"status": "ok"}