"""Provider-agnostic LLM client: disk cache, retries, token logging.

Every response is cached by a hash of (provider, model, prompt, schema),
so re-running costs nothing. Switch providers in config.yaml.
Usage summary:  python -m src.llm_client
Groq models:    python -m src.llm_client --models
"""
import csv
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path


class LLMClient:
    def __init__(self, cfg):
        llm = cfg["llm"]
        self.provider = llm["provider"]
        self.model = llm["model"]
        self.max_tokens = llm.get("max_tokens", 2000)
        self.temperature = llm.get("temperature", 0)
        self.sprint = cfg.get("sprint", "")
        self.cache_dir = Path(cfg["cache_dir"])
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.token_log = Path(cfg["token_log"])
        self.token_log.parent.mkdir(parents=True, exist_ok=True)
        self.cache_hits = 0
        self.api_calls = 0
        if self.provider == "anthropic":
            import anthropic
            self._client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env
            self._retryable = (anthropic.RateLimitError, anthropic.APIConnectionError,
                               anthropic.InternalServerError)
        elif self.provider == "groq":
            import groq
            self._client = groq.Groq()  # reads GROQ_API_KEY from env
            self._retryable = (groq.RateLimitError, groq.APIConnectionError,
                               groq.InternalServerError)
        else:
            # Add other backends here (e.g. Gemini) with the same extract_json contract.
            raise ValueError(f"Unsupported provider: {self.provider}")

    # ---------- public ----------
    def extract_json(self, system, user, tool_name, schema):
        """Return a dict matching `schema`. Cached on disk."""
        key = hashlib.sha256(json.dumps(
            {"p": self.provider, "m": self.model, "t": self.temperature,
             "s": system, "u": user, "schema": schema}, sort_keys=True).encode()).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            self.cache_hits += 1
            return json.loads(path.read_text(encoding="utf-8"))["result"]

        result, usage = self._with_retry(system, user, tool_name, schema)
        self.api_calls += 1
        path.write_text(json.dumps({"result": result, "model": self.model, "usage": usage}),
                        encoding="utf-8")
        self._log_tokens(usage)
        return result

    # ---------- internals ----------
    def _with_retry(self, system, user, tool_name, schema, attempts=6):
        delay = 5
        for attempt in range(attempts):
            try:
                call = self._call_groq if self.provider == "groq" else self._call_anthropic
                return call(system, user, tool_name, schema)
            except self._retryable as e:
                if attempt == attempts - 1:
                    raise
                print(f"  {type(e).__name__}; retrying in {delay}s")
                time.sleep(delay)
                delay = min(delay * 2, 120)

    def _call_anthropic(self, system, user, tool_name, schema):
        # Forcing a tool call makes the model return JSON that matches `schema`.
        resp = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            tools=[{"name": tool_name,
                    "description": "Record the extracted statements.",
                    "input_schema": schema}],
            tool_choice={"type": "tool", "name": tool_name},
            messages=[{"role": "user", "content": user}],
        )
        if resp.stop_reason == "max_tokens":
            raise RuntimeError("Output truncated; raise llm.max_tokens")
        block = next(b for b in resp.content if b.type == "tool_use")
        usage = {"input_tokens": resp.usage.input_tokens,
                 "output_tokens": resp.usage.output_tokens}
        return block.input, usage

    def _call_groq(self, system, user, tool_name, schema):
        # OpenAI-style function calling; forcing the tool returns JSON matching `schema`.
        resp = self._client.chat.completions.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=0,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
            tools=[{"type": "function",
                    "function": {"name": tool_name,
                                 "description": "Record the extracted statements.",
                                 "parameters": schema}}],
            tool_choice={"type": "function", "function": {"name": tool_name}},
        )
        choice = resp.choices[0]
        if choice.finish_reason == "length":
            raise RuntimeError("Output truncated; raise llm.max_tokens")
        calls = choice.message.tool_calls or []
        raw = calls[0].function.arguments if calls else (choice.message.content or "")
        result = json.loads(raw)  # raises if the model returned invalid JSON
        usage = {"input_tokens": resp.usage.prompt_tokens,
                 "output_tokens": resp.usage.completion_tokens}
        return result, usage

    def _log_tokens(self, usage):
        new = not self.token_log.exists()
        with open(self.token_log, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["timestamp", "sprint", "provider", "model",
                            "input_tokens", "output_tokens"])
            w.writerow([datetime.now(timezone.utc).isoformat(), self.sprint, self.provider,
                        self.model, usage["input_tokens"], usage["output_tokens"]])


def summarize(token_log="reports/token_log.csv"):
    totals = {}
    with open(token_log, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            k = (r["sprint"], r["model"])
            t = totals.setdefault(k, [0, 0, 0])
            t[0] += 1
            t[1] += int(r["input_tokens"])
            t[2] += int(r["output_tokens"])
    print(f"{'sprint':<10}{'model':<32}{'calls':>7}{'input':>12}{'output':>12}")
    for (s, m), (c, i, o) in sorted(totals.items()):
        print(f"{s:<10}{m:<32}{c:>7}{i:>12,}{o:>12,}")


def list_groq_models():
    from dotenv import load_dotenv
    import groq
    load_dotenv()
    for m in sorted(groq.Groq().models.list().data, key=lambda m: m.id):
        print(m.id)


if __name__ == "__main__":
    import sys
    if "--models" in sys.argv:
        list_groq_models()   # python -m src.llm_client --models
    else:
        summarize()          # python -m src.llm_client