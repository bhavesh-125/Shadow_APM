from fastapi import FastAPI

app = FastAPI(title="ShadowAPM")


@app.get("/health")
def health():
    return {"status": "ok"}