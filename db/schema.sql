-- Database schema for bank chatbot
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS accounts (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    account_ref VARCHAR(32) NOT NULL,
    balance NUMERIC(12, 2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'USD',
    as_of TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS account_rates (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    account_ref VARCHAR(32) NOT NULL,
    rate_type VARCHAR(16) NOT NULL,
    rate_value NUMERIC(6, 4) NOT NULL,
    effective_date DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    account_ref VARCHAR(32) NOT NULL,
    txn_id VARCHAR(32) NOT NULL,
    txn_date DATE NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    description TEXT
);

CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    product_code VARCHAR(16) UNIQUE NOT NULL,
    name VARCHAR(128) NOT NULL,
    description TEXT,
    min_balance NUMERIC(12, 2) DEFAULT 0
);

CREATE TABLE IF NOT EXISTS product_rates (
    id SERIAL PRIMARY KEY,
    product_code VARCHAR(16) NOT NULL,
    rate_type VARCHAR(16) NOT NULL,
    rate_value NUMERIC(6, 4) NOT NULL,
    effective_date DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS document_chunks (
    id SERIAL PRIMARY KEY,
    source_id VARCHAR(64) UNIQUE NOT NULL,
    tier VARCHAR(16) NOT NULL,
    text TEXT NOT NULL,
    embedding vector(384)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(64) NOT NULL,
    query_text TEXT NOT NULL,
    response_text TEXT NOT NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_accounts_user ON accounts(user_id);
CREATE INDEX IF NOT EXISTS idx_doc_chunks_embedding ON document_chunks USING ivfflat (embedding vector_cosine_ops);
