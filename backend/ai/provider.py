"""Local mock AI provider for NEXUS workflows."""

from dataclasses import dataclass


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


def get_ai_provider() -> MockAIProvider:
    return MockAIProvider()
