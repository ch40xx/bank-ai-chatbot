from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    llm_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "qwen3:14b"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    database_url: str = "postgresql://bankchat:bankchat@localhost:5432/bankchat"

    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"

    domain_accept_threshold: float = 0.65
    domain_reject_threshold: float = 0.45

    predicate_retry_cap: int = 3
    verification_retry_cap: int = 1

    embedding_model: str = "all-MiniLM-L6-v2"

    langsmith_api_key: str = ""
    langsmith_project: str = "bank-chatbot"

    api_host: str = "0.0.0.0"
    api_port: int = 8000


settings = Settings()
