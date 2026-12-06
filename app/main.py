from fastapi import FastAPI

app = FastAPI(
    title="API DE GESTION DE ESPACIOS DE TRABAJO",
    version = "1.0.0"
    )

@app.get("/health")
def healt_check():
    return {"status": "ok"}