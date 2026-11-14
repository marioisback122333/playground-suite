import time
from fastapi import FastAPI

app = FastAPI(title="Vibe App")

@app.get("/")
def read_root():
    return {"status": "ok", "message": "Vibe coding active!"}

@app.get("/health")
def health():
    return {"healthy": True}

@app.get("/time")
def get_time():
    return {"timestamp": time.time()}
