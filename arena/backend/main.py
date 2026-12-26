from fastapi import FastAPI, HTTPException, Path, Query
from pydantic import BaseModel, field_validator, Field
from database import Base, engine
from app.models.game import Game_Structure as Game
from routers import game
from fastapi import Depends
from auth import get_current_user
from fastapi.middleware.cors import CORSMiddleware
from app.models.api_key import APIKey
from routers import api_key 
from agent.budget import GlobalBudget

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Rule Detective",
    description= "Backend for the rule detective"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/auth/me")
def get_me(current_user: str = Depends(get_current_user)):
    return {
        "message": "Authentication successful",
        "user_id": current_user
    }

@app.get("/")
def root():
    return {"message" : "Rule detective arena is running"}

app.include_router(
    game.router,
    prefix="/games"
)
app.include_router(
    api_key.router,
    prefix="/api_keys"
)