# ==============================================================================
# Dockerfile — Layanan RAG Bangjun Bot (IndoBERTweet + Google ADK + MCP Toolbox)
# Kompatibel dengan Hugging Face Spaces (Docker SDK, 16GB RAM, port 7860) & Cloud Run
# Build context: Bangjun-beta/gen-ai/
#   docker build -f rag_service/Dockerfile -t bangjun-rag-service .
# ==============================================================================

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860 \
    MCP_TOOLBOX_URL=http://127.0.0.1:5000 \
    AUTO_START_MCP_TOOLBOX=false

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Unduh binary resmi googleapis/mcp-toolbox (Linux amd64 v1.0.0)
RUN curl -fsSL "https://storage.googleapis.com/mcp-toolbox-for-databases/v1.0.0/linux/amd64/toolbox" \
    -o /usr/local/bin/toolbox \
    && chmod +x /usr/local/bin/toolbox

# Buat user non-root (standar keamanan Hugging Face Spaces uid 1000)
RUN useradd -m -u 1000 appuser

WORKDIR /app

# Instal PyTorch CPU terlebih dahulu agar image ramping, lalu dependensi RAG service
COPY rag_service/requirements.txt /app/rag_service/requirements.txt
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install -r /app/rag_service/requirements.txt

# Salin aset Knowledge Base, Intent Pipeline, dan RAG Service
COPY --chown=appuser:appuser bangjun_intent_dataset/knowledge_base /app/bangjun_intent_dataset/knowledge_base
COPY --chown=appuser:appuser intent_pipeline /app/intent_pipeline
COPY --chown=appuser:appuser rag_service /app/rag_service

RUN chmod +x /app/rag_service/entrypoint.sh

USER appuser
EXPOSE 7860

ENTRYPOINT ["/app/rag_service/entrypoint.sh"]
