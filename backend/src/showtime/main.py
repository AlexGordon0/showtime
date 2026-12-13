from fastapi import FastAPI
from sqlalchemy import text

from showtime.api import cinemas, films, showtimes
from showtime.db import engine

app = FastAPI()

app.include_router(showtimes.router)
app.include_router(cinemas.router)
app.include_router(films.router)


@app.get("/health")
def health() -> dict[str, str]:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}
