from contextlib import asynccontextmanager
from fastapi import FastAPI
from app import models  # noqa: F401  (registers every table with Base.metadata)
from app.core.config import settings
from app.core.database import Base, engine
from app.routers import items, users

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.include_router(users.router)
app.include_router(items.router)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/hello")
def hello():
    print("hello")