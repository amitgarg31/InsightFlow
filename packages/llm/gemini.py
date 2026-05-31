import json
from typing import Any

import google.generativeai as genai

from packages.core.config import settings
from packages.llm.base import LLMResponse


class GeminiProvider:
    provider = "gemini"

    def __init__(self) -> None:
        if settings.gemini_api_key:
            genai.configure(api_key=settings.gemini_api_key)

    async def complete(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        json_schema: dict | None = None,
        temperature: float = 0.3,
    ) -> LLMResponse:
        model_name = model or settings.gemini_model
        system = ""
        parts: list[str] = []
        for msg in messages:
            if msg["role"] == "system":
                system = msg["content"]
            else:
                role = "User" if msg["role"] == "user" else "Model"
                parts.append(f"{role}: {msg['content']}")

        prompt = "\n".join(parts)
        if system:
            prompt = f"System: {system}\n\n{prompt}"

        generation_config: dict[str, Any] = {"temperature": temperature}
        if json_schema:
            generation_config["response_mime_type"] = "application/json"

        gm = genai.GenerativeModel(model_name, generation_config=generation_config)
        response = await gm.generate_content_async(prompt)

        content = response.text or ""
        if json_schema and content:
            try:
                json.loads(content)
            except json.JSONDecodeError:
                pass

        usage = getattr(response, "usage_metadata", None)
        input_tokens = getattr(usage, "prompt_token_count", 0) or 0
        output_tokens = getattr(usage, "candidates_token_count", 0) or 0

        return LLMResponse(
            content=content,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            model=model_name,
            provider=self.provider,
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        model = settings.embedding_model
        results = []
        for text in texts:
            result = genai.embed_content(model=f"models/{model}", content=text)
            results.append(result["embedding"])
        return results
