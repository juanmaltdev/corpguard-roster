# CorpGuard Roster

A shift management app I built to replace paper rosters for multi-site security teams. It tracks daily assignments, calculates monthly hours automatically, and blocks shifts that go over legal monthly limits.

## Why I built it

Managing guards across multiple sites on paper or spreadsheets usually ends in calculation mistakes and compliance issues. This app handles the math on the backend: it dynamically checks whether a month has 30 or 31 days (enforcing a 200h or 208h cap) and renders a full-month matrix with overload warnings once someone hits 190h.

## Architecture & Security

```text
Browser (:3000) -> Nginx -> [Internal Docker Network] -> FastAPI (:8000) -> PostgreSQL 15
```

- **No exposed backend or DB:** Only Nginx binds to the host (`3000:80`). FastAPI and Postgres live inside an isolated Docker bridge network (`corpguard-network`).
- **Server-side API key injection:** The browser never sees the API key. Nginx injects `X-API-Key` using `envsubst` templates, and FastAPI checks it with `secrets.compare_digest` to avoid timing attacks.
- **Slim runtime container:** Multi-stage Alpine build running as a non-root user (`appuser`). Package managers (`apk`, `pip`) are stripped from the final image, and there's a native Python `HEALTHCHECK`.
- **Vanilla JS frontend:** Kept it lightweight without frameworks. All dynamic data rendered into the DOM goes through an HTML escaper to prevent XSS.

## Stack

- **Backend:** Python 3.11, FastAPI, SQLAlchemy (async), AsyncPG, Pydantic v2, Uvicorn
- **Database:** PostgreSQL 15 (Alpine)
- **Frontend:** Vanilla JS, HTML5, CSS3
- **Infra:** Docker, Docker Compose, Nginx (Alpine)

## Running it locally

1. Clone the repo:

   ```bash
   git clone https://github.com/juanmaltdev/corpguard-roster.git
   ```

2. Set up your `.env` file:

   ```bash
   cp .env.example .env
   ```

   Open `.env` and replace the placeholder values for `POSTGRES_PASSWORD` and `API_KEY_SECRET`.

3. Spin up the containers:

   ```bash
   docker compose up --build -d
   ```

4. Open `http://localhost:3000`.
