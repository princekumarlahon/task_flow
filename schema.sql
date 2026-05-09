-- ============================================================
--  Smart Task Management System — PostgreSQL Schema
-- ============================================================

-- Drop existing tables (for clean re-runs)
DROP TABLE IF EXISTS tasks;
DROP TABLE IF EXISTS users;

-- ── Users ──────────────────────────────────────────────────
CREATE TABLE users (
    id          SERIAL PRIMARY KEY,
    username    VARCHAR(80)  UNIQUE NOT NULL,
    email       VARCHAR(120) UNIQUE NOT NULL,
    password    TEXT         NOT NULL,              -- bcrypt hash
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- ── Tasks ──────────────────────────────────────────────────
CREATE TABLE tasks (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER      NOT NULL
                    REFERENCES users(id) ON DELETE CASCADE,
    title       VARCHAR(200) NOT NULL,
    description TEXT,
    priority    VARCHAR(10)  NOT NULL DEFAULT 'medium'
                    CHECK (priority IN ('low','medium','high')),
    status      VARCHAR(20)  NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending','in_progress','completed')),
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- ── Indexes ────────────────────────────────────────────────
CREATE INDEX idx_tasks_user_id  ON tasks(user_id);
CREATE INDEX idx_tasks_status   ON tasks(status);
CREATE INDEX idx_tasks_priority ON tasks(priority);
CREATE INDEX idx_users_email    ON users(email);
