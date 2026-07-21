import pytest

class MockOfflineLLMClient:
    def complete(self, prompt: str, temperature: float = 0) -> str:
        raise RuntimeError("Mocked offline mode for testing")

@pytest.fixture(autouse=True)
def mock_instructor_and_openai(monkeypatch):
    """Automatically mock LLM services to prevent slow network attempts in tests."""
    try:
        import instructor
        def raise_offline(*args, **kwargs):
            raise RuntimeError("Mocked offline mode for testing")
        monkeypatch.setattr(instructor, "from_openai", raise_offline)
    except ImportError:
        pass

    try:
        import stages.llm_client
        monkeypatch.setattr(stages.llm_client, "get_llm_client", lambda: MockOfflineLLMClient())
    except ImportError:
        pass
