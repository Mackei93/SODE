-- SODE v2.0 database schema (spec section 10)
-- Target: PostgreSQL 15+ with the pgvector extension.
-- Every evidence-bearing row references provenance(id). The provenance table is
-- append-only. Names are indicative; reconcile with v1 where marked.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;   -- gen_random_uuid()

-- ===========================================================================
-- Configuration & control
-- ===========================================================================
CREATE TABLE domains (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT UNIQUE NOT NULL,
    description TEXT,
    enabled     BOOLEAN NOT NULL DEFAULT TRUE,
    config_json JSONB   NOT NULL DEFAULT '{}',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE sources (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    kind       TEXT NOT NULL CHECK (kind IN ('literature','bibliometric','dataset')),
    name       TEXT NOT NULL,
    base_url   TEXT,
    auth_tier  TEXT NOT NULL DEFAULT 'open' CHECK (auth_tier IN ('open','licensed','controlled')),
    rate_limit INT,
    licence    TEXT,
    enabled    BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (kind, name)
);

CREATE TABLE weight_profiles (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name         TEXT NOT NULL,
    weights_json JSONB NOT NULL,          -- must sum to 1.0 (enforced in app)
    caps_json    JSONB NOT NULL DEFAULT '{}',
    active       BOOLEAN NOT NULL DEFAULT FALSE,
    version      INT NOT NULL DEFAULT 1,
    created_by   TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE agent_config (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    role        TEXT NOT NULL,
    enabled     BOOLEAN NOT NULL DEFAULT TRUE,
    schedule    TEXT,                      -- cron-like, or NULL for on-demand
    params_json JSONB NOT NULL DEFAULT '{}',
    budget_json JSONB NOT NULL DEFAULT '{}',
    version     INT NOT NULL DEFAULT 1
);

CREATE TABLE budgets (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scope       TEXT NOT NULL CHECK (scope IN ('cycle','discovery','agent')),
    ref_id      UUID,
    tokens_cap  BIGINT,
    api_cap     INT,
    compute_cap NUMERIC,
    spend_cap   NUMERIC,
    spent_json  JSONB NOT NULL DEFAULT '{}',
    status      TEXT NOT NULL DEFAULT 'ok'
);

CREATE TABLE cycles (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    started_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at       TIMESTAMPTZ,
    strategy       TEXT CHECK (strategy IN ('bottom_up','top_down','both')),
    cutoff_date    DATE,                   -- set for backtesting runs
    config_version TEXT,
    status         TEXT NOT NULL DEFAULT 'running',
    result_summary JSONB
);

-- ===========================================================================
-- Provenance (append-only) -- referenced by every evidence-bearing row
-- ===========================================================================
CREATE TABLE provenance (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    actor         TEXT NOT NULL,           -- agent / connector
    action        TEXT,
    source        TEXT NOT NULL,           -- DOI / PMID / accession / URL
    query         TEXT,
    retrieved_at  TIMESTAMPTZ,
    response_hash TEXT,
    synthetic     BOOLEAN NOT NULL DEFAULT FALSE,
    notes         TEXT
);

-- ===========================================================================
-- Evidence & knowledge
-- ===========================================================================
CREATE TABLE documents (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    type         TEXT NOT NULL CHECK (type IN ('article','preprint','dataset_doc')),
    doi          TEXT,
    pmid         TEXT,
    title        TEXT,
    year         INT,
    pub_date     DATE,                      -- used by the temporal firewall
    venue        TEXT,
    fields       TEXT[],
    retrieved_at TIMESTAMPTZ,
    hash         TEXT,
    licence      TEXT,
    provenance_id UUID REFERENCES provenance(id),
    UNIQUE (doi),
    UNIQUE (pmid)
);

CREATE TABLE claims (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id  UUID REFERENCES documents(id),
    text         TEXT NOT NULL,
    normalized   TEXT,
    variables_json JSONB NOT NULL DEFAULT '{}',
    evidence_tier TEXT,
    stance       TEXT,
    embedding    vector(768),
    provenance_id UUID REFERENCES provenance(id)
);

CREATE TABLE citation_edges (
    citing_doc UUID REFERENCES documents(id),
    cited_doc  UUID REFERENCES documents(id),
    context    TEXT,
    provenance_id UUID REFERENCES provenance(id),
    PRIMARY KEY (citing_doc, cited_doc)
);

CREATE TABLE orphans (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_id         UUID REFERENCES claims(id),
    isolation_metrics_json JSONB NOT NULL DEFAULT '{}',
    reason           TEXT,
    detected_in_cycle UUID REFERENCES cycles(id),
    provenance_id    UUID REFERENCES provenance(id)
);

CREATE TABLE contradictions (
    id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_a   UUID REFERENCES claims(id),
    claim_b   UUID REFERENCES claims(id),
    type      TEXT,
    conditions TEXT,
    provenance_id UUID REFERENCES provenance(id)
);

CREATE TABLE cross_domain_links (
    id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_a   UUID REFERENCES claims(id),
    claim_b   UUID REFERENCES claims(id),
    domain_a  TEXT,
    domain_b  TEXT,
    shared_mechanism TEXT NOT NULL,
    strength  NUMERIC,
    provenance_id UUID REFERENCES provenance(id)
);

-- ===========================================================================
-- Hypotheses & validation
-- ===========================================================================
CREATE TABLE hypotheses (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cycle_id        UUID REFERENCES cycles(id),
    strategy        TEXT CHECK (strategy IN ('bottom_up','top_down')),
    statement       TEXT NOT NULL,
    variables_json  JSONB NOT NULL DEFAULT '{}',
    predicted_effect TEXT,
    domains         TEXT[],
    testability     TEXT,
    status          TEXT NOT NULL DEFAULT 'proposed',
    provenance_id   UUID REFERENCES provenance(id)
);

CREATE TABLE mechanisms (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id UUID REFERENCES hypotheses(id),
    step_no      INT,
    statement    TEXT,
    support_ref  TEXT,
    is_assumption BOOLEAN NOT NULL DEFAULT FALSE,
    provenance_id UUID REFERENCES provenance(id)
);

CREATE TABLE datasets (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id UUID REFERENCES hypotheses(id),
    repository    TEXT,
    accession     TEXT,
    n             INT,
    variables_present TEXT[],
    access_terms  TEXT,
    suitability   TEXT,
    resolvable    BOOLEAN NOT NULL DEFAULT FALSE,
    provenance_id UUID REFERENCES provenance(id)
);

CREATE TABLE analysis_plans (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id   UUID REFERENCES hypotheses(id),
    plan_json       JSONB NOT NULL,
    controls_json   JSONB NOT NULL,          -- confounding, multiple-testing, leakage, selection
    preregistered_at TIMESTAMPTZ NOT NULL,    -- MUST predate results
    hash            TEXT
);

CREATE TABLE validations (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id UUID REFERENCES hypotheses(id),
    plan_id       UUID REFERENCES analysis_plans(id),
    cohort_set    TEXT[],
    results_json  JSONB,
    effect_size   NUMERIC,
    ci_low        NUMERIC,
    ci_high       NUMERIC,
    diagnostics_json JSONB,
    code_ref      TEXT,
    env_lock_ref  TEXT,
    seeds         INT[],
    manifest_ref  TEXT,
    reproduced    BOOLEAN NOT NULL DEFAULT FALSE,
    provenance_id UUID REFERENCES provenance(id)
);

-- ===========================================================================
-- Audit, impact, ranking
-- ===========================================================================
CREATE TABLE novelty_audits (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id UUID REFERENCES hypotheses(id),
    verdict       TEXT,
    novelty_score NUMERIC,
    closest_prior_art TEXT[],
    differentiation TEXT,
    provenance_id UUID REFERENCES provenance(id)
);

CREATE TABLE citation_audits (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id UUID REFERENCES hypotheses(id),
    refs_checked  INT,
    broken        TEXT[],
    retracted     TEXT[],
    misrepresented TEXT[],
    passed        BOOLEAN
);

CREATE TABLE critiques (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id UUID REFERENCES hypotheses(id),
    items_json    JSONB NOT NULL DEFAULT '[]',
    max_severity  INT,
    addressed     BOOLEAN NOT NULL DEFAULT FALSE
);

-- MEASURED indicators only (spec 6.4). Never store a predicted citation count here.
CREATE TABLE bibliometrics (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    subject_kind  TEXT NOT NULL CHECK (subject_kind IN ('topic','hypothesis')),
    subject_id    UUID,
    indicator     TEXT NOT NULL,
    value_measured NUMERIC NOT NULL,
    source        TEXT NOT NULL,
    retrieved_at  TIMESTAMPTZ NOT NULL
);

-- SPECULATIVE projections, physically separate from measured values (spec 6.4).
CREATE TABLE impact_projections (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id UUID REFERENCES hypotheses(id),
    scenario      TEXT,
    reach_range_json    JSONB NOT NULL,     -- {"low":..,"high":..} -- NOT a point count
    audience_range_json JSONB NOT NULL,
    method        TEXT NOT NULL,
    confidence    NUMERIC NOT NULL,
    speculative   BOOLEAN NOT NULL DEFAULT TRUE CHECK (speculative = TRUE)
);

CREATE TABLE scores (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id UUID REFERENCES hypotheses(id),
    profile_id    UUID REFERENCES weight_profiles(id),
    subscores_json JSONB NOT NULL,
    total         NUMERIC NOT NULL,
    gates_passed  BOOLEAN NOT NULL,
    capped_reason TEXT,
    gate_failures TEXT[]
);

CREATE TABLE discoveries (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    hypothesis_id UUID REFERENCES hypotheses(id),
    cycle_id      UUID REFERENCES cycles(id),
    rank          INT,
    dossier_ref   TEXT,
    status        TEXT NOT NULL DEFAULT 'proposed' CHECK (status IN ('proposed','approved','rejected')),
    decided_by    TEXT,
    decided_at    TIMESTAMPTZ
);

-- ===========================================================================
-- Evaluation & governance
-- ===========================================================================
CREATE TABLE backtests (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cutoff_date   DATE NOT NULL,
    config_version TEXT,
    baseline      TEXT,                      -- 'conventional_search' | 'lbd_abc' | ...
    metrics_json  JSONB,                     -- precision, fpr, novelty, reproducibility, impact-accuracy
    firewall_ok   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE agent_runs (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cycle_id    UUID REFERENCES cycles(id),
    role        TEXT NOT NULL,
    inputs_ref  TEXT,
    outputs_ref TEXT,
    tokens      BIGINT DEFAULT 0,
    api_calls   INT DEFAULT 0,
    compute     NUMERIC DEFAULT 0,
    wall_clock  NUMERIC DEFAULT 0,
    cost        NUMERIC DEFAULT 0,
    status      TEXT NOT NULL DEFAULT 'ok'
);

CREATE TABLE approvals (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    subject_kind TEXT NOT NULL CHECK (subject_kind IN ('discovery','action')),
    subject_id  UUID NOT NULL,
    reviewer    TEXT NOT NULL,
    decision    TEXT NOT NULL CHECK (decision IN ('approved','rejected')),
    reason      TEXT,
    decided_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ===========================================================================
-- Helpful indexes
-- ===========================================================================
CREATE INDEX idx_documents_pub_date ON documents (pub_date);
CREATE INDEX idx_claims_document    ON claims (document_id);
CREATE INDEX idx_hypotheses_cycle   ON hypotheses (cycle_id);
CREATE INDEX idx_bibliometrics_subj ON bibliometrics (subject_kind, subject_id);
CREATE INDEX idx_scores_hypothesis  ON scores (hypothesis_id);
CREATE INDEX idx_discoveries_cycle  ON discoveries (cycle_id);
-- Vector index for semantic retrieval over claims (tune lists to corpus size):
CREATE INDEX idx_claims_embedding ON claims USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
