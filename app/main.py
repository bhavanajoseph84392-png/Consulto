from fastapi import FastAPI
from app.leads import router as leads_router
app = FastAPI()
app.include_router(leads_router)

@app.get("/health")
def health():
    return {"status": "ok"}