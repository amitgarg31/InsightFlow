import json
from dataclasses import dataclass

from packages.llm.factory import get_llm_provider
from packages.research.models import AgentType


@dataclass
class AgentResult:
    output: dict
    input_tokens: int
    output_tokens: int
    model: str
    provider: str


JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "key_points": {"type": "array", "items": {"type": "string"}},
        "citations": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number"},
    },
    "required": ["summary", "key_points"],
}


def _prompt_for(agent_type: AgentType, subject: str) -> str:
    prompts = {
        AgentType.research: f"Analyze the company/startup context for: {subject}",
        AgentType.competitor: f"Provide competitor analysis for: {subject}",
        AgentType.risk: f"List and explain key business risks for: {subject}",
        AgentType.opportunity: f"List and explain growth opportunities for: {subject}",
        AgentType.report: f"Synthesize final strategic report for: {subject}",
    }
    return prompts[agent_type]


async def run_agent(agent_type: AgentType, subject: str, context: str = "") -> AgentResult:
    llm = get_llm_provider()
    response = await llm.complete(
        [
            {"role": "system", "content": "You are a structured business analyst AI."},
            {
                "role": "user",
                "content": f"{_prompt_for(agent_type, subject)}\nContext:\n{context}",
            },
        ],
        json_schema=JSON_SCHEMA,
    )
    try:
        output = json.loads(response.content)
    except json.JSONDecodeError:
        output = {"summary": response.content, "key_points": [], "citations": [], "confidence": 0.5}
    return AgentResult(
        output=output,
        input_tokens=response.input_tokens,
        output_tokens=response.output_tokens,
        model=response.model,
        provider=response.provider,
    )
