import os
from flask import Flask, jsonify, request
from flask_cors import CORS
import psycopg2


def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "db"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "pose_scores"),
        user=os.getenv("DB_USER", "pose_user"),
        password=os.getenv("DB_PASSWORD", "pose_password"),
    )


app = Flask(__name__)
CORS(app)


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/api/highscores/<user_name>")
def get_user_highscores(user_name):
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT exercise, high_score
                FROM highscores
                WHERE user_name = %s
                ORDER BY exercise ASC
                """,
                (user_name,),
            )
            rows = cur.fetchall()

    return jsonify(
        {
            "user_name": user_name,
            "highscores": [{"exercise": row[0], "high_score": float(row[1])} for row in rows],
        }
    )


@app.post("/api/score")
def submit_score():
    data = request.get_json(silent=True) or {}
    user_name = (data.get("user_name") or "").strip()
    exercise = (data.get("exercise") or "").strip().lower()
    score = data.get("score")

    if not user_name:
        return jsonify({"error": "user_name is required"}), 400
    if not exercise:
        return jsonify({"error": "exercise is required"}), 400
    try:
        score = float(score)
    except (TypeError, ValueError):
        return jsonify({"error": "score must be a number"}), 400

    is_new_highscore = False
    high_score = score

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT high_score
                FROM highscores
                WHERE user_name = %s AND exercise = %s
                """,
                (user_name, exercise),
            )
            existing = cur.fetchone()

            if existing is None:
                cur.execute(
                    """
                    INSERT INTO highscores (user_name, exercise, high_score)
                    VALUES (%s, %s, %s)
                    """,
                    (user_name, exercise, score),
                )
                is_new_highscore = True
                high_score = score
            else:
                current_best = float(existing[0])
                high_score = current_best
                if score > current_best:
                    cur.execute(
                        """
                        UPDATE highscores
                        SET high_score = %s, updated_at = NOW()
                        WHERE user_name = %s AND exercise = %s
                        """,
                        (score, user_name, exercise),
                    )
                    is_new_highscore = True
                    high_score = score

        conn.commit()

    return jsonify(
        {
            "user_name": user_name,
            "exercise": exercise,
            "score": score,
            "high_score": high_score,
            "is_new_highscore": is_new_highscore,
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
