# Run on this Windows device

## Current Docker setup

The backend currently runs in Docker at http://127.0.0.1:8003.
Start it with `docker compose -f compose.backend.yml up -d --build`.
Start the frontend with `start-frontend.cmd`, then open http://127.0.0.1:5173.
The frontend's private environment file currently points to port 8003.
See `deploy/DOCKER_RENDER.md` for restart and Render instructions.

## Optional native setup

If switching back to the native backend below, set the frontend API base URL
back to http://127.0.0.1:8001 and restart Vite.

Double-click `start-backend.cmd` and `start-frontend.cmd` in this folder.
Keep both terminal windows open, then open http://127.0.0.1:5173.
To stop, press Ctrl+C in each terminal.

Create an account in the signup screen, or use privately shared demo credentials.

Backend API documentation: http://127.0.0.1:8001/docs

This setup uses `.venv-local` (Python 3.10), Node.js 22, and the database configured privately in `.env`.
The copied `.venv` belongs to another device; do not use it.
Local uploads and downloaded search-model files are in `local-data/`.
The database currently uses Supabase PostgreSQL.
The original database in `backend/` is preserved.
The background worker runs inside the backend; no separate worker is needed.

Tesseract is configured in `.env` at `D:\tesseract\tesseract.exe` with English data.
Docker and PostgreSQL are not required for this local setup.
Gemini is optional: without a key, the app can answer with extracted passages.
To enable Gemini, set your own `GEMINI_API_KEY` and an available `GEMINI_MODEL`
in `.env`, then restart the backend. Provider access and quota are required.

The `.env` file contains local configuration and secrets; keep it private.
If a port is already in use, stop the existing project server before restarting.
