from dataclasses import dataclass
import json
import os
from collections.abc import Sequence

import httpx


@dataclass(frozen=True)
class Evidence:
    page: int
    score: float
    text: str


@dataclass(frozen=True)
class GeneratedAnswer:
    answer: str
    citations: list[int]
    provider: str


class AnswerProvider:
    async def generate(self, question: str, evidence: Sequence[Evidence]) -> GeneratedAnswer:
        raise NotImplementedError


class ExtractiveAnswerProvider(AnswerProvider):
    async def generate(self, question: str, evidence: Sequence[Evidence]) -> GeneratedAnswer:
        if not evidence:
            return GeneratedAnswer(
                "I could not find relevant text in this document.", [], "extractive"
            )
        return GeneratedAnswer(
            "Relevant excerpts: " + " ".join(item.text for item in evidence),
            [item.page for item in evidence],
            "extractive",
        )


class OpenAIAnswerProvider(AnswerProvider):
    def __init__(self) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY", "")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required when LLM_PROVIDER=openai")

    async def generate(self, question: str, evidence: Sequence[Evidence]) -> GeneratedAnswer:
        context = "\n\n".join(f"[page {item.page}] {item.text}" for item in evidence)
        prompt = (
            "Answer only from the supplied evidence. Return JSON with exactly two fields: "
            '"answer" (string) and "citations" (array of page numbers). Cite only pages '
            "that directly support the answer. If the evidence is insufficient, say so.\n\n"
            f"Question: {question}\nEvidence:\n{context}"
        )
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": "You are a precise document QA assistant."},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        result = json.loads(content)
        return GeneratedAnswer(
            answer=str(result.get("answer", "")),
            citations=[int(page) for page in result.get("citations", [])],
            provider="openai",
        )


def create_answer_provider() -> AnswerProvider:
    if os.getenv("LLM_PROVIDER", "extractive") == "openai":
        return OpenAIAnswerProvider()
    return ExtractiveAnswerProvider()

