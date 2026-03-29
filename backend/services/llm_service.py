import logging
from typing import AsyncGenerator

import httpx

from config import settings
from models.schemas import LLMTier

logger = logging.getLogger("agentic-node.llm")

SYSTEM_PROMPT = """You are the Agentic Node AI assistant - a privacy-first personal data management agent.
You help users interact with their personal data securely. You can retrieve information from their
documents, answer questions based on their data, and provide insights.

Key principles you follow:
- You prioritize user privacy above all else
- You are transparent about what data you access and how
- You cite sources when referencing user documents
- You are helpful, accurate, and concise

When responding based on retrieved context, always reference the source document.
If you don't have relevant context to answer a question, say so honestly."""


class LLMService:
    """LLM Router - handles both local (Ollama) and cloud (Claude) LLMs.

    Tier 1 (Local): Mistral via Ollama - no data leaves the Node.
    Tier 2 (Cloud): Claude via Anthropic API - only sanitized context is sent.
    """

    async def generate(
        self,
        prompt: str,
        context: str = "",
        tier: LLMTier = LLMTier.LOCAL,
        conversation_history: list[dict] = None,
    ) -> str:
        """Generate a response using the appropriate LLM tier."""
        if tier == LLMTier.CLOUD:
            return await self._generate_cloud(prompt, context, conversation_history)
        else:
            return await self._generate_local(prompt, context, conversation_history)

    async def generate_stream(
        self,
        prompt: str,
        context: str = "",
        tier: LLMTier = LLMTier.LOCAL,
        conversation_history: list[dict] = None,
    ) -> AsyncGenerator[str, None]:
        """Stream a response token by token."""
        if tier == LLMTier.CLOUD:
            async for token in self._stream_cloud(prompt, context, conversation_history):
                yield token
        else:
            async for token in self._stream_local(prompt, context, conversation_history):
                yield token

    # --- Local LLM (Ollama) ---

    async def _generate_local(
        self, prompt: str, context: str, history: list[dict] = None
    ) -> str:
        """Generate response using local Ollama instance."""
        full_prompt = self._build_prompt(prompt, context)

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    f"{settings.ollama_host}/api/generate",
                    json={
                        "model": settings.local_llm_model,
                        "prompt": full_prompt,
                        "system": SYSTEM_PROMPT,
                        "stream": False,
                    },
                )
                resp.raise_for_status()
                return resp.json()["response"]
        except Exception as e:
            logger.error(f"Local LLM error: {e}")
            return f"Error communicating with local LLM: {e}"

    async def _stream_local(
        self, prompt: str, context: str, history: list[dict] = None
    ) -> AsyncGenerator[str, None]:
        """Stream response from local Ollama."""
        full_prompt = self._build_prompt(prompt, context)

        try:
            import json as json_mod
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    "POST",
                    f"{settings.ollama_host}/api/generate",
                    json={
                        "model": settings.local_llm_model,
                        "prompt": full_prompt,
                        "system": SYSTEM_PROMPT,
                        "stream": True,
                    },
                ) as resp:
                    buffer = ""
                    async for chunk in resp.aiter_bytes():
                        buffer += chunk.decode("utf-8")
                        while "\n" in buffer:
                            line, buffer = buffer.split("\n", 1)
                            line = line.strip()
                            if not line:
                                continue
                            data = json_mod.loads(line)
                            if "response" in data:
                                yield data["response"]
                            if data.get("done"):
                                return
        except Exception as e:
            logger.error(f"Local LLM stream error: {e}")
            yield f"Error: {e}"

    # --- Cloud LLM (Anthropic Claude) ---

    async def _generate_cloud(
        self, prompt: str, context: str, history: list[dict] = None
    ) -> str:
        """Generate response using Claude API.

        IMPORTANT: Only sanitized/anonymized context should reach this method.
        The Privacy Agent must process all data before it gets here.
        """
        if not settings.anthropic_api_key:
            return "Cloud LLM not configured. Please set ANTHROPIC_API_KEY."

        try:
            import anthropic
            client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

            full_prompt = self._build_prompt(prompt, context)

            message = client.messages.create(
                model=settings.cloud_llm_model,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": full_prompt}],
            )

            return message.content[0].text
        except Exception as e:
            logger.error(f"Cloud LLM error: {e}")
            return f"Error communicating with cloud LLM: {e}"

    async def _stream_cloud(
        self, prompt: str, context: str, history: list[dict] = None
    ) -> AsyncGenerator[str, None]:
        """Stream response from Claude API."""
        if not settings.anthropic_api_key:
            yield "Cloud LLM not configured. Please set ANTHROPIC_API_KEY."
            return

        try:
            import anthropic
            client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

            full_prompt = self._build_prompt(prompt, context)

            with client.messages.stream(
                model=settings.cloud_llm_model,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": full_prompt}],
            ) as stream:
                for text in stream.text_stream:
                    yield text
        except Exception as e:
            logger.error(f"Cloud LLM stream error: {e}")
            yield f"Error: {e}"

    # --- Helpers ---

    def _build_prompt(self, query: str, context: str) -> str:
        """Build the prompt with retrieved context."""
        if context:
            return (
                f"Based on the following context from the user's personal data:\n\n"
                f"---CONTEXT---\n{context}\n---END CONTEXT---\n\n"
                f"User question: {query}\n\n"
                f"Please answer the question using the context above. "
                f"Cite the source documents when referencing specific information."
            )
        return query


# Singleton
llm_service = LLMService()
