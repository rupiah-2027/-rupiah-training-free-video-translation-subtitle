"""Local vLLM chat completions for Hy-MT2."""

from openai import OpenAI

DEFAULT_MODEL = "tencent/Hy-MT2-7B"
DEFAULT_BASE_URL = "http://127.0.0.1:9090/v1"


def make_client(base_url: str = DEFAULT_BASE_URL) -> OpenAI:
    return OpenAI(base_url=base_url, api_key="not-needed")


def complete(client: OpenAI, prompt: str, model: str, temperature: float = 0.0) -> str:
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        top_p=0.6,
        max_tokens=512,
        seed=0,
        extra_body={"top_k": 20, "repetition_penalty": 1.05},
    )
    return (response.choices[0].message.content or "").strip()
