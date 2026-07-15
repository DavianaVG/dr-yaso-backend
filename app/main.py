
from fastapi import FastAPI

app = FastAPI(title="Dr. Yaso Backend API")

@app.get("/")
def read_root():
    return {
        "status": "online",
        "message": "¡El backend de Dr. Yaso está funcionando perfectamente!"
    }

@app.get("/items/{item_id}")
def read_item(item_id: int, q: str = None):
    return {"item_id": item_id, "q": q}