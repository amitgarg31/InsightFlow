from packages.core.config import settings
from packages.llm.base import LLMProvider
from packages.llm.gemini import GeminiProvider
from packages.llm.openai_compat import OpenAICompatProvider


def get_llm_provider() -> LLMProvider:
    if settings.llm_provider == "openai":
        return OpenAICompatProvider()
    return GeminiProvider()
