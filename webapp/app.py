import time
import uuid
from dataclasses import dataclass

import cv2
import mediapipe as mp
import numpy as np
import requests
import os
from flask import Flask, Response, redirect, render_template, request, url_for

from exercise.logic import update_from_landmarks

app = Flask(__name__)

API_BASE = os.getenv("API_BASE", "http://localhost:5000/api")
mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils

EXERCISES = {
    "curl": "Curl Counter",
    "jumping_jacks": "Jumping Jacks Counter",
    "pushup": "Pushup Counter",
    "pullup": "Pullup Counter",
    "squat": "Squat Counter",
    "dips": "Dips Counter",
    "plank": "Plank Counter",
}


def fetch_highscore(user_name, exercise):
    try:
        res = requests.get(f"{API_BASE}/highscores/{user_name}", timeout=4)
        if res.status_code != 200:
            return 0.0
        data = res.json()
        for row in data.get("highscores", []):
            if row.get("exercise") == exercise:
                return float(row.get("high_score", 0))
    except requests.RequestException:
        return 0.0
    return 0.0


def submit_score(user_name, exercise, score):
    try:
        res = requests.post(
            f"{API_BASE}/score",
            json={"user_name": user_name, "exercise": exercise, "score": score},
            timeout=4,
        )
        if res.status_code == 200:
            return res.json()
    except requests.RequestException:
        return None
    return None


def _error_jpeg_frame(message: str) -> bytes:
    w, h = 960, 540
    img = np.zeros((h, w, 3), dtype=np.uint8)
    cv2.rectangle(img, (0, 0), (w, h), (20, 20, 20), -1)
    cv2.putText(img, "Camera unavailable", (30, 80), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 180, 255), 3)
    y = 140
    for line in (message or "").splitlines()[:6]:
        cv2.putText(img, line[:80], (30, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (240, 240, 240), 2)
        y += 42
    ok, buffer = cv2.imencode(".jpg", img)
    return buffer.tobytes() if ok else b""


@dataclass
class SessionState:
    user_name: str
    exercise: str
    exercise_label: str
    counter: float = 0.0
    stage: str = "idle"
    highscore: float = 0.0
    stop_requested: bool = False
    finished: bool = False
    result_payload: dict | None = None
    plank_start: float | None = None
    plank_total: float = 0.0
    init_error: str | None = None

    def __post_init__(self):
        self.state = {
            "curl": "down",
            "jumping_jacks": "closed",
            "pushup": "up",
            "pullup": "down",
            "squat": "up",
            "dips": "up",
        }
        self.highscore = fetch_highscore(self.user_name, self.exercise)
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            self.init_error = (
                "Could not open /dev/video0.\n"
                "If running in Docker, pass the camera device to the container.\n"
                "Example: devices: ['/dev/video0:/dev/video0']"
            )
            self.pose = None
            return
        self.pose = mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5)

    def close(self):
        try:
            if self.pose is not None:
                self.pose.close()
        except Exception:
            pass
        try:
            self.cap.release()
        except Exception:
            pass

    def update_from_landmarks(self, lm):
        update_from_landmarks(self, lm, mp_pose)

    def finalize(self):
        if self.finished:
            return
        if self.exercise == "plank" and self.plank_start is not None:
            self.plank_total += time.time() - self.plank_start
            self.counter = self.plank_total
            self.plank_start = None
        payload = submit_score(self.user_name, self.exercise, float(self.counter))
        self.result_payload = payload
        self.finished = True
        self.close()


sessions = {}


@app.get("/")
def index():
    return render_template("index.html", exercises=EXERCISES)


@app.post("/start")
def start():
    user_name = (request.form.get("user_name") or "").strip()
    exercise = (request.form.get("exercise") or "").strip()
    if not user_name or exercise not in EXERCISES:
        return redirect(url_for("index"))
    sid = str(uuid.uuid4())
    sessions[sid] = SessionState(user_name=user_name, exercise=exercise, exercise_label=EXERCISES[exercise])
    return redirect(url_for("session_page", sid=sid))


@app.get("/session/<sid>")
def session_page(sid):
    state = sessions.get(sid)
    if not state:
        return redirect(url_for("index"))
    return render_template("session.html", sid=sid, state=state)


def generate_frames(sid):
    state = sessions.get(sid)
    if not state:
        return
    if state.init_error:
        frame = _error_jpeg_frame(state.init_error)
        if frame:
            while not state.stop_requested:
                yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n")
                time.sleep(0.2)
        state.finalize()
        return
    while not state.stop_requested:
        ok, frame = state.cap.read()
        if not ok:
            break
        image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = state.pose.process(image) if state.pose is not None else None
        image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
        if results and results.pose_landmarks:
            state.update_from_landmarks(results.pose_landmarks.landmark)
            mp_drawing.draw_landmarks(image, results.pose_landmarks, mp_pose.POSE_CONNECTIONS)

        cv2.rectangle(image, (0, 0), (680, 120), (35, 35, 35), -1)
        score_text = f"{state.counter:.1f}s" if state.exercise == "plank" else str(int(state.counter))
        best_text = f"{state.highscore:.1f}s" if state.exercise == "plank" else str(int(state.highscore))
        cv2.putText(image, f"User: {state.user_name}", (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.putText(image, f"Exercise: {state.exercise_label}", (10, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
        cv2.putText(image, f"Stage: {state.stage}", (10, 78), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (100, 255, 100), 2)
        cv2.putText(
            image, f"Score: {score_text}   Best: {best_text}", (10, 104), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 200, 0), 2
        )

        ok, buffer = cv2.imencode(".jpg", image)
        if not ok:
            continue
        yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n")

    state.finalize()


@app.get("/video_feed/<sid>")
def video_feed(sid):
    return Response(generate_frames(sid), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.post("/stop/<sid>")
def stop(sid):
    state = sessions.get(sid)
    if not state:
        return redirect(url_for("index"))
    state.stop_requested = True
    time.sleep(0.3)
    return redirect(url_for("result", sid=sid))


@app.get("/result/<sid>")
def result(sid):
    state = sessions.get(sid)
    if not state:
        return redirect(url_for("index"))
    if not state.finished:
        state.stop_requested = True
        state.finalize()

    payload = state.result_payload or {}
    is_new = bool(payload.get("is_new_highscore", False))
    score = payload.get("score", state.counter)
    best = payload.get("high_score", state.highscore)
    html = render_template("result.html", state=state, score=score, best=best, is_new=is_new)
    # prevent unbounded growth in long-running containers
    sessions.pop(sid, None)
    return html


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
