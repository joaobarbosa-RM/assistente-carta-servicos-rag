-- Rode este arquivo num banco vazio do PostgreSQL (pgAdmin > Query Tool)
-- A extensão pgvector precisa estar instalada no servidor, veja o README
-- Para recomeçar do zero: DROP TABLE IF EXISTS mensagens, conversas, trechos, documentos;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE documentos (
    id SERIAL PRIMARY KEY,
    titulo VARCHAR(200) NOT NULL UNIQUE,
    fonte VARCHAR(300),
    criado_em TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE trechos (
    id SERIAL PRIMARY KEY,
    documento INTEGER NOT NULL REFERENCES documentos(id) ON DELETE CASCADE,
    posicao INTEGER NOT NULL,
    texto TEXT NOT NULL,
    embedding vector(768) NOT NULL      -- o 768 precisa ser igual ao DIMENSOES do config.py
);

CREATE TABLE conversas (
    id SERIAL PRIMARY KEY,
    cidadao VARCHAR(50) NOT NULL,
    chave VARCHAR(30) NOT NULL,
    criado_em TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE mensagens (
    id SERIAL PRIMARY KEY,
    conversa INTEGER NOT NULL REFERENCES conversas(id),
    autor VARCHAR(20) NOT NULL CHECK (autor IN ('cidadao', 'bot')),
    texto TEXT NOT NULL,
    fontes JSON,
    criado_em TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_trechos_documento ON trechos(documento);
CREATE INDEX idx_mensagens_conversa ON mensagens(conversa);

-- índice HNSW: deixa a busca por similaridade rápida quando tem muitos trechos
CREATE INDEX idx_trechos_embedding ON trechos USING hnsw (embedding vector_cosine_ops);
