PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL CHECK(length(trim(display_name)) > 0),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS appointments (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK(length(trim(title)) > 0),
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    location TEXT,
    notes TEXT,
    CHECK(end_time > start_time)
);
CREATE INDEX IF NOT EXISTS ix_appointments_owner_start ON appointments(owner_id, start_time);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK(length(trim(title)) > 0),
    due_date TEXT NOT NULL,
    priority TEXT NOT NULL CHECK(priority IN ('Low', 'Medium', 'High')),
    status TEXT NOT NULL CHECK(status IN ('Not Started', 'In Progress', 'Completed'))
);
CREATE INDEX IF NOT EXISTS ix_tasks_owner_due ON tasks(owner_id, due_date);

CREATE TABLE IF NOT EXISTS goals (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK(length(trim(title)) > 0),
    target_value NUMERIC,
    target_date TEXT,
    start_date TEXT NOT NULL,
    current_progress NUMERIC NOT NULL DEFAULT 0 CHECK(current_progress >= 0),
    description TEXT,
    status TEXT NOT NULL CHECK(status IN ('Active', 'PendingCompletion', 'Completed')),
    completion_prompt_dismissed INTEGER NOT NULL DEFAULT 0 CHECK(completion_prompt_dismissed IN (0, 1)),
    CHECK(target_value IS NOT NULL OR target_date IS NOT NULL),
    CHECK(target_value IS NULL OR target_value > 0)
);
CREATE INDEX IF NOT EXISTS ix_goals_owner_status ON goals(owner_id, status);

CREATE TABLE IF NOT EXISTS goal_progress (
    id TEXT PRIMARY KEY,
    goal_id TEXT NOT NULL REFERENCES goals(id) ON DELETE CASCADE,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount NUMERIC NOT NULL CHECK(amount >= 0),
    recorded_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_goal_progress_goal ON goal_progress(goal_id, recorded_at);

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK(length(trim(title)) > 0),
    event_datetime TEXT NOT NULL,
    location TEXT,
    description TEXT,
    notification_offset TEXT NOT NULL DEFAULT 'None'
        CHECK(notification_offset IN ('None', '5 minutes', '1 hour', '1 day'))
);
CREATE INDEX IF NOT EXISTS ix_events_owner_datetime ON events(owner_id, event_datetime);

CREATE TABLE IF NOT EXISTS budgets (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    category TEXT,
    category_key TEXT NOT NULL DEFAULT '',
    amount NUMERIC NOT NULL CHECK(amount > 0),
    alert_threshold INTEGER NOT NULL DEFAULT 80 CHECK(alert_threshold BETWEEN 1 AND 100),
    alert_generated INTEGER NOT NULL DEFAULT 0 CHECK(alert_generated IN (0, 1)),
    CHECK(period_end >= period_start),
    UNIQUE(owner_id, period_start, period_end, category_key)
);
CREATE INDEX IF NOT EXISTS ix_budgets_owner_period ON budgets(owner_id, period_start, period_end);

-- Expenses are intentionally not FK-linked to budgets: deleting a budget must retain expenses.
CREATE TABLE IF NOT EXISTS expenses (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount NUMERIC NOT NULL CHECK(amount > 0),
    expense_date TEXT NOT NULL,
    category TEXT NOT NULL CHECK(length(trim(category)) > 0),
    description TEXT
);
CREATE INDEX IF NOT EXISTS ix_expenses_owner_date_category ON expenses(owner_id, expense_date, category);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    scheduled_for TEXT NOT NULL,
    offset_minutes INTEGER NOT NULL CHECK(offset_minutes IN (5, 60, 1440)),
    status TEXT NOT NULL DEFAULT 'Scheduled' CHECK(status IN ('Scheduled', 'Fired', 'Cancelled')),
    fired_at TEXT,
    read_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_notifications_due ON notifications(status, scheduled_for);

CREATE TABLE IF NOT EXISTS budget_alerts (
    id TEXT PRIMARY KEY,
    budget_id TEXT NOT NULL REFERENCES budgets(id) ON DELETE CASCADE,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    alert_type TEXT NOT NULL CHECK(alert_type IN ('Threshold', 'OverBudget')),
    created_at TEXT NOT NULL,
    UNIQUE(budget_id, period_start, period_end, alert_type)
);
