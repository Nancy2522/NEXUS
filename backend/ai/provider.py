"""AI providers for NEXUS workflows."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class AIResponse:
    provider: str
    model: str
    output: str


class MockAIProvider:
    name = "mock"
    model = "nexus-local-v1"

    def generate(
        self,
        prompt: str,
        instruction: str = ""
    ) -> AIResponse:
        prompt = prompt.strip()

        if not prompt:
            raise ValueError("AI prompt cannot be empty.")

        output = f"Mock AI response: {prompt}"

        if instruction.strip():
            output += f"\nInstruction: {instruction.strip()}"

        return AIResponse(
            provider=self.name,
            model=self.model,
            output=output
        )


class OpenAIProvider:
    name = "openai"

    def __init__(self):
        self.model = os.getenv("OPENAI_MODEL", "").strip()

    def generate(
        self,
        prompt: str,
        instruction: str = ""
    ) -> AIResponse:
        prompt = prompt.strip()

        if not prompt:
            raise ValueError("AI prompt cannot be empty.")

        if not os.getenv("OPENAI_API_KEY", "").strip():
            raise ValueError("OPENAI_API_KEY is not configured.")

        if not self.model:
            raise ValueError("OPENAI_MODEL is not configured.")

        from openai import OpenAI, OpenAIError

        try:
            with OpenAI(timeout=30.0, max_retries=0) as client:
                response = client.responses.create(
                    model=self.model,
                    input=prompt,
                    instructions=instruction.strip() or None
                )

            output = response.output_text.strip()

            if not output:
                raise ValueError("OpenAI returned no text.")

            return AIResponse(
                provider=self.name,
                model=response.model,
                output=output
            )

        except OpenAIError:
            raise ValueError(
                "OpenAI request failed. Check the API "
                "configuration and account access."
            ) from None


def get_ai_provider():
    provider = os.getenv(
        "NEXUS_AI_PROVIDER", "mock"
    ).strip().lower()

    if provider == "mock":
        return MockAIProvider()

    if provider == "openai":
        return OpenAIProvider()

    raise ValueError("Unsupported AI provider.")