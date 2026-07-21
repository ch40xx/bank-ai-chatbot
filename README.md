# Bank Internal-Knowledge Chatbot

Tier-aware, grounded banking Q&A pipeline built with LangGraph.

See `docs/PRODUCT_SPEC.md` and `PROJECT_SPEC.md` for full specification.

## Quick start

```bash
cp .env.example .env
uv pip install -e ".[dev]"
pytest tests/unit -q
uvicorn api.main:app --reload
```
