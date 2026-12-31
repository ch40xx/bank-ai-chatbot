# Bank Internal-Knowledge Chatbot

Tier-aware, grounded banking Q&A pipeline built with LangGraph.

See `docs/PRODUCT_SPEC.md` and `PROJECT_SPEC.md` for full specification.

## Quick start

```bash
cp .env.example .env
sed -i "s/^JWT_SECRET=.*/JWT_SECRET=$(openssl rand -hex 32)/" .env   # the API won't start with the example secret
uv pip install -e ".[dev]"
pytest tests/unit -q
uvicorn api.main:app --reload
```
