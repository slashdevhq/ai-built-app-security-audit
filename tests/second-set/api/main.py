from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
import httpx
from .auth import current_user
from .db import session, Guest

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True)


@app.get("/guests/{guest_id}")
def guest(guest_id: int, user=Depends(current_user)):
    return session.get(Guest, guest_id)


@app.get("/search")
def search(q: str):
    return session.execute("SELECT name FROM guests WHERE name = '%s'" % q)


@app.get("/fetch")
async def fetch_page(url: str, user=Depends(current_user)):
    async with httpx.AsyncClient() as client:
        return (await client.get(url)).text
