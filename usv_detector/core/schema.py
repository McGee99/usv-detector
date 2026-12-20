"""SQLite schema definition (DDL) for ``project.db``.

One module, one source of truth for table shape. Column names and types
mirror ARCHITECTURE-5.md Section 2 field-for-field; all ``*_json`` columns
store ``json.dumps`` text (see ``serialization.py``), all UUID/enum/datetime
columns store their ``TEXT`` serialization.

``CURRENT_SCHEMA_VERSION`` is the version this schema builds; it is also
the value written into ``project.json``'s ``schema_version`` field at
project-creation time (see ``core/project.py``). Future schema changes are
added as new entries in ``core/migrations.py``'s ``MIGRATIONS`` list, each
bumping this constant.
"""

from __future__ import annotations

CURRENT_SCHEMA_VERSION = 1

# Applied once, as migration version 1, by core/migrations.py.
# Statement order matters: parents before children (foreign key targets
# must already exist), and `models`/`job_runs` before `callsets` since
# callsets reference both.
INITIAL_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    audio_mode TEXT NOT NULL CHECK (audio_mode IN ('absolute', 'relative')),
    created_at TEXT NOT NULL,
    modified_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS models (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    model_type TEXT NOT NULL CHECK (model_type IN ('detector', 'denoiser')),
    version TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft', 'validated', 'promoted', 'deprecated')),
    file_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    training_data_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recordings (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    filename TEXT NOT NULL,
    file_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    sample_rate INTEGER NOT NULL,
    duration_s REAL NOT NULL,
    channel_count INTEGER NOT NULL,
    imported_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('available', 'missing', 'corrupt'))
);
CREATE INDEX IF NOT EXISTS idx_recordings_project_id ON recordings(project_id);

CREATE TABLE IF NOT EXISTS job_runs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    job_type TEXT NOT NULL CHECK (job_type IN ('detection', 'denoising', 'export', 'import', 'legacy_import')),
    status TEXT NOT NULL CHECK (status IN ('queued', 'running', 'complete', 'failed', 'interrupted')),
    triggered_by TEXT NOT NULL CHECK (triggered_by IN ('human', 'scheduler')),
    model_id TEXT REFERENCES models(id),
    parameters_json TEXT NOT NULL,
    input_refs_json TEXT NOT NULL,
    output_refs_json TEXT NOT NULL,
    error_summary TEXT,
    started_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_job_runs_project_id ON job_runs(project_id);
CREATE INDEX IF NOT EXISTS idx_job_runs_status ON job_runs(status);

CREATE TABLE IF NOT EXISTS callsets (
    id TEXT PRIMARY KEY,
    recording_id TEXT NOT NULL REFERENCES recordings(id),
    producer_type TEXT NOT NULL CHECK (producer_type IN ('detection', 'hand_scored', 'denoised', 'legacy_import')),
    parent_id TEXT REFERENCES callsets(id),
    model_id TEXT REFERENCES models(id),
    job_run_id TEXT REFERENCES job_runs(id),
    status TEXT NOT NULL CHECK (status IN ('working', 'partial', 'complete', 'failed')),
    call_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    modified_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_callsets_recording_id ON callsets(recording_id);
CREATE INDEX IF NOT EXISTS idx_callsets_parent_id ON callsets(parent_id);

CREATE TABLE IF NOT EXISTS calls (
    id TEXT PRIMARY KEY,
    callset_id TEXT NOT NULL REFERENCES callsets(id),
    time_start_s REAL NOT NULL,
    time_end_s REAL NOT NULL,
    freq_min_hz REAL NOT NULL,
    freq_max_hz REAL NOT NULL,
    score REAL,
    accept_state TEXT NOT NULL CHECK (accept_state IN ('accepted', 'rejected', 'unreviewed')),
    label TEXT,
    slope REAL,
    sinuosity REAL,
    power_db REAL,
    tonality REAL,
    created_at TEXT NOT NULL,
    modified_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_calls_callset_id ON calls(callset_id);

CREATE TABLE IF NOT EXISTS snapshots (
    id TEXT PRIMARY KEY,
    callset_id TEXT NOT NULL REFERENCES callsets(id),
    created_at TEXT NOT NULL,
    state_json TEXT NOT NULL
);
-- Supports "latest snapshot for a callset" lookups used on every state
-- reconstruction (see ReviewAction below).
CREATE INDEX IF NOT EXISTS idx_snapshots_callset_created ON snapshots(callset_id, created_at DESC);

CREATE TABLE IF NOT EXISTS review_actions (
    id TEXT PRIMARY KEY,
    -- Deliberately NOT a foreign key to calls(id): a Call can be deleted
    -- (the `delete` action itself), but the ReviewAction recording that
    -- deletion must remain in the audit trail forever. Referential
    -- integrity for call_id is enforced at the application layer
    -- (usv_detector.review) instead of the schema layer.
    call_id TEXT NOT NULL,
    callset_id TEXT NOT NULL REFERENCES callsets(id),
    snapshot_id TEXT REFERENCES snapshots(id),
    action TEXT NOT NULL CHECK (action IN ('accept', 'reject', 'relabel', 'draw', 'delete', 'move', 'resize')),
    actor TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('human', 'denoiser')),
    previous_state_json TEXT NOT NULL,
    new_state_json TEXT NOT NULL,
    timestamp TEXT NOT NULL
);
-- Reconstruction replays every uncommitted action (snapshot_id IS NULL)
-- for a callset, in timestamp order — this is the hot path as history
-- grows, so it gets a dedicated covering index.
CREATE INDEX IF NOT EXISTS idx_review_actions_callset_uncommitted
    ON review_actions(callset_id, snapshot_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_review_actions_call_id ON review_actions(call_id);

CREATE TABLE IF NOT EXISTS exports (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id),
    job_run_id TEXT NOT NULL REFERENCES job_runs(id),
    source_callset_ids_json TEXT NOT NULL,
    file_path TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    filter_criteria_json TEXT NOT NULL,
    export_schema_version TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_exports_project_id ON exports(project_id);
"""
