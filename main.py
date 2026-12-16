import secrets
import string
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, FileResponse
from pydantic import BaseModel, HttpUrl
from pathlib import Path
from database import get_conn, init_db
import re
import time
from collections import defaultdict

RESERVED_CODES = {"docs", "redoc", "openapi.json", "shorten", "stats"}
RATE_LIMIT = 10
RATE_WINDOW = 60
request_logs: dict[str, list[float]] = defaultdict(list)


class ShortenRequest(BaseModel):
    url: HttpUrl 
    custom_code: str | None = None

app = FastAPI(title="URL Shortener")
BASE_DIR = Path(__file__).resolve().parent
init_db()

ALPHABET = string.ascii_letters + string.digits


def generate_code(length: int = 6) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

@app.get("/")
def root():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.post("/shorten")
def shorten_url(payload: ShortenRequest, request: Request):
    check_rate_limit(request.client.host if request.client else "unknown")
    original_url = str(payload.url)
    with get_conn() as conn:
        if payload.custom_code:
            code = payload.custom_code
            if not re.fullmatch(r"[A-Za-z0-9_-]{3,20}", code):
                raise HTTPException(
                    status_code=400,
                    detail="Alias must be 3-20 characters (letters, digits, - or _)",
                )
            if code.lower() in RESERVED_CODES:
                raise HTTPException(status_code=400, detail="This alias is reserved")
            if conn.execute("SELECT 1 FROM urls WHERE code = ?", (code,)).fetchone():
                raise HTTPException(status_code=409, detail="Custom alias already taken")
        else:
            code = generate_code()
            while conn.execute("SELECT 1 FROM urls WHERE code = ?", (code,)).fetchone():
                code = generate_code()

        conn.execute("INSERT INTO urls (code, original_url) VALUES (?, ?)", (code, original_url))
    short_url = f"{request.base_url}{code}"
    return {"code": code, "short_url": short_url, "original_url": original_url}


@app.get("/stats/{code}")
def get_stats(code: str):
    with get_conn() as conn:
        url_row = conn.execute(
            "SELECT code, original_url, created_at FROM urls WHERE code = ?", (code,)
        ).fetchone()
        if url_row is None:
            raise HTTPException(status_code=404, detail="Short URL not found")

        total_clicks = conn.execute(
            "SELECT COUNT(*) FROM clicks WHERE code = ?", (code,)
        ).fetchone()[0]

        daily_clicks = [
            dict(r)
            for r in conn.execute(
                """
                SELECT DATE(clicked_at) AS date, COUNT(*) AS count
                FROM clicks WHERE code = ?
                GROUP BY DATE(clicked_at)
                ORDER BY date ASC
                """,
                (code,),
            ).fetchall()
        ]

        recent_clicks = [
            dict(r)
            for r in conn.execute(
                """
                SELECT clicked_at, referer, user_agent
                FROM clicks WHERE code = ?
                ORDER BY clicked_at DESC
                LIMIT 10
                """,
                (code,),
            ).fetchall()
        ]

    return {
        "code": url_row["code"],
        "original_url": url_row["original_url"],
        "created_at": url_row["created_at"],
        "total_clicks": total_clicks,
        "daily_clicks": daily_clicks,
        "recent_clicks": recent_clicks,
    }

@app.get("/{code}")
def redirect_to_url(code: str, request: Request):
    with get_conn() as conn:
        row = conn.execute("SELECT original_url FROM urls WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Short URL not found")
        conn.execute(
            "INSERT INTO clicks (code, referer, user_agent) VALUES (?, ?, ?)",
            (code, request.headers.get("referer"), request.headers.get("user-agent")),)
        return RedirectResponse(url=row["original_url"], status_code=302)

def check_rate_limit(client_ip: str):
    now = time.time()
    recent = [t for t in request_logs[client_ip] if now - t < RATE_WINDOW]
    if len(recent) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again later.")
    recent.append(now)
    request_logs[client_ip] = recent
