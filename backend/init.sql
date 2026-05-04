CREATE TABLE IF NOT EXISTS highscores (
    id SERIAL PRIMARY KEY,
    user_name VARCHAR(100) NOT NULL,
    exercise VARCHAR(50) NOT NULL,
    high_score NUMERIC NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE(user_name, exercise)
);
