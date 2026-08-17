# LLM providers

`oaim extract` uses an LLM to turn transcripts into structured memories.
Everything else (`add`, `recall`, `search`, ...) works fully offline.

## Choosing a provider

`oaim doctor` prints the provider that will be used. The selection order:

1. `OAIM_LLM_PROVIDER` if set to `openai`, `anthropic` or `ollama`
2. `OPENAI_API_KEY` set -> OpenAI-compatible provider
3. `ANTHROPIC_API_KEY` set -> Anthropic provider
4. otherwise -> local Ollama (best for privacy, needs a running server)

## OpenAI-compatible endpoints

Any endpoint speaking `POST /chat/completions` works - OpenAI, DeepSeek,
Moonshot, vLLM, LM Studio, llama.cpp server, ...

```bash
export OPENAI_API_KEY=sk-...
export OPENAI_MODEL=gpt-4o-mini          # optional
export OPENAI_BASE_URL=https://api.openai.com/v1   # optional
```

## Anthropic

```bash
export ANTHROPIC_API_KEY=sk-ant-...
export ANTHROPIC_MODEL=claude-3-5-haiku-latest   # optional
```

## Ollama (local, private)

```bash
ollama pull llama3.1          # one-time
export OLLAMA_MODEL=llama3.1  # optional
oaim extract --file transcript.md
```

No data leaves your machine when using Ollama.

## Using oaim inside your own scripts

The client is intentionally dependency-free, so it can be embedded in
other tools without dragging an SDK in:

```python
from oaim.llm import get_client

client = get_client()
answer = client.complete("You are a helpful assistant.", "What is oaim?")
```
