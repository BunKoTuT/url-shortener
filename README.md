# URL Shortener & Click Analytics

[![CI](https://github.com/BunKoTuT/url-shortener/actions/workflows/ci.yml/badge.svg)](https://github.com/BunKoTuT/url-shortener/actions/workflows/ci.yml)

A full-stack URL shortener with real-time click analytics, custom aliases, and sliding-window rate limiting — built with **FastAPI**, **SQLite**, **Tailwind CSS**, and **Chart.js**.

![URL Shortener & Analytics UI](docs/screenshot.png)

## Features
- **URL Shortening:** Generates collision-checked 6-character Base62 short codes (`62^6 ≈ 56.8B` combinations) with automatic Pydantic URL validation
- **Custom Aliases:** Supports user-defined short codes with regex validation, reserved-route protection, and `409 Conflict` duplicate handling
- **Click Analytics Dashboard:** Tracks every redirect (`timestamp`, `referer`, `user-agent`) and renders daily click bar charts with Chart.js
- **Rate Limiting:** Per-IP sliding-window rate limiter (`10 requests / 60s`) returning `429 Too Many Requests`
- **Security Best Practices:** Parameterized SQL queries (prevents SQL injection) and DOM `textContent` rendering (prevents XSS)
- **Automated Tests & CI:** Full API test suite with FastAPI `TestClient` + GitHub Actions CI

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Web UI for creating short links and viewing analytics |
| `POST` | `/shorten` | Create a short URL (`{"url": "...", "custom_code": "..."}`) |
| `GET` | `/{code}` | Redirect (`302 Found`) to the original URL and log the click |
| `GET` | `/stats/{code}` | Return total clicks, daily click counts, and latest 10 clicks |
| `GET` | `/docs` | Interactive OpenAPI (Swagger) documentation |

## Design Highlights
- **Why HTTP `302` instead of `301`?** Browsers aggressively cache `301` permanent redirects, which would bypass the server on repeat clicks and undercount analytics. `302` ensures every visit is tracked accurately.
- **Scaling Rate Limiting:** Currently uses an in-memory sliding window per IP; in a multi-instance deployment this can be swapped to a shared Redis store using `INCR` + `EXPIRE`.

## Quick Start

```bash
git clone https://github.com/BunKoTuT/url-shortener.git
cd url-shortener
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Then open:
- App UI: http://127.0.0.1:8000
- Swagger API Docs: http://127.0.0.1:8000/docs

## Run Tests

```bash
python3 -m unittest -v
```
