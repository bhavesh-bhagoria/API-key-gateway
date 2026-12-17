
from fastapi import FastAPI
from app.api.organizations import router as organization_router
from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.api.api_keys import router as api_key_router
from app.api.quotes import router as quote_router

from app.api.usage import router as usage_router




app = FastAPI(
    title="API Key Gateway",
    description="A subscription-based API gateway",
    version="1.0.0",
)

app.include_router(organization_router)
app.include_router(api_key_router)
app.include_router(quote_router)
app.include_router(usage_router)

@app.get("/")
def home():
    return {"message": "API Key Gateway is running"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}



@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"database": "connected"}
