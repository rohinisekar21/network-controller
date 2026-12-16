from fastapi import FastAPI

app = FastAPI(title="Network Device Controller")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
