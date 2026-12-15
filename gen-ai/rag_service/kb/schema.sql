-- =============================================================================
-- Skema Knowledge Base RAG Kedai Bangjun (Kompatibel dengan Neon pgvector & PG Lokal)
-- Mendukung pencarian semantik melalui googleapis/mcp-toolbox (embeddedBy Gemini)
-- =============================================================================

DO $$
BEGIN
  CREATE EXTENSION IF NOT EXISTS vector;
EXCEPTION
  WHEN OTHERS THEN
    RAISE NOTICE 'Ekstensi pgvector tidak tersedia di instance ini; menggunakan fallback kolom FLOAT8[] + pure-SQL cosine similarity.';
END
$$;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector') THEN
    EXECUTE $sql$
      CREATE TABLE IF NOT EXISTS rag_kb_chunks (
        chunk_id TEXT PRIMARY KEY,
        doc_type TEXT NOT NULL CHECK (doc_type IN ('menu', 'sauce', 'store_info', 'faq')),
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        price_rp INTEGER,
        has_sauce BOOLEAN NOT NULL DEFAULT FALSE,
        spice_level TEXT,
        is_verified BOOLEAN NOT NULL DEFAULT TRUE,
        content TEXT NOT NULL,
        metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
        embedding VECTOR(768) NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
      );
    $sql$;

    EXECUTE $sql$
      CREATE INDEX IF NOT EXISTS idx_rag_kb_embedding_hnsw
      ON rag_kb_chunks USING hnsw (embedding vector_cosine_ops);
    $sql$;

    EXECUTE $sql$
      CREATE OR REPLACE FUNCTION rag_cosine_similarity(vec_a vector, query_vec_text text)
      RETURNS float8
      LANGUAGE sql IMMUTABLE STRICT AS $fn$
        SELECT 1.0 - (vec_a <=> translate(trim(query_vec_text), '{}', '[]')::vector);
      $fn$;
    $sql$;
  ELSE
    EXECUTE $sql$
      CREATE TABLE IF NOT EXISTS rag_kb_chunks (
        chunk_id TEXT PRIMARY KEY,
        doc_type TEXT NOT NULL CHECK (doc_type IN ('menu', 'sauce', 'store_info', 'faq')),
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        price_rp INTEGER,
        has_sauce BOOLEAN NOT NULL DEFAULT FALSE,
        spice_level TEXT,
        is_verified BOOLEAN NOT NULL DEFAULT TRUE,
        content TEXT NOT NULL,
        metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
        embedding FLOAT8[] NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
      );
    $sql$;

    EXECUTE $sql$
      CREATE OR REPLACE FUNCTION rag_cosine_similarity(vec_a float8[], query_vec_text text)
      RETURNS float8
      LANGUAGE sql IMMUTABLE STRICT AS $fn$
        WITH q AS (
          SELECT (val)::float8 AS b, ord
          FROM jsonb_array_elements_text(translate(trim(query_vec_text), '{}', '[]')::jsonb)
               WITH ORDINALITY AS t(val, ord)
        )
        SELECT COALESCE(
          SUM(vec_a[q.ord] * q.b) /
          NULLIF(SQRT(SUM(vec_a[q.ord] * vec_a[q.ord])) * SQRT(SUM(q.b * q.b)), 0.0),
          0.0
        )
        FROM q;
      $fn$;
    $sql$;
  END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_rag_kb_doc_type ON rag_kb_chunks(doc_type);
CREATE INDEX IF NOT EXISTS idx_rag_kb_category ON rag_kb_chunks(category);
CREATE INDEX IF NOT EXISTS idx_rag_kb_price ON rag_kb_chunks(price_rp) WHERE price_rp IS NOT NULL;
