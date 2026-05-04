# Exercise Monitor

This project provides a webcam-based exercise coach with:

- Curl counter
- Jumping jacks counter
- Pushup counter
- Pullup counter
- Squat counter
- Dips counter
- Plank timer (counts hold time in seconds)

Users enter their name, choose an exercise, and run a live pose tracking session on the web app.

## Architecture

- `webapp`: Flask web UI with Python MediaPipe + OpenCV exercise logic
- `backend`: Flask API for highscores
- `db`: PostgreSQL in a separate container with persistent volume

## Run

```bash
docker compose up --build
```

Open:
- Web app: [`http://localhost:8080`](http://localhost:8080)
- Backend health: [http://localhost:5000/health](http://localhost:5000/health)

## Persistence

PostgreSQL data is stored in the named Docker volume `postgres_data`, so highscores remain after container restarts/recreates.
