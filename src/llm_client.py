"""Provider-agnostic LLM client: disk cache, retries, token logging.

Every response is cached by a hash of (provider, model, prompt, schema),
so re-running costs nothing. Switch providers in config.yaml.
Usage summary:  python -m src.llm_client
Groq models:    python -m src.llm_client --models
"""
import csv
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path


class MissingKeyError(RuntimeError):
    """The provider's API key is not set (and the answer is not in the cache)."""


class LLMClient:
    def __init__(self, cfg):
        llm = cfg["llm"]
        self.provider = llm["provider"]
        self.model = llm["model"]
        self.max_tokens = llm.get("max_tokens", 2000)
        self.temperature = llm.get("temperature", 0)
        self.effort = llm.get("effort")          # anthropic: low | medium | high | xhigh | max
        self.fallbacks = llm.get("fallbacks")    # anthropic: "default" = server-side refusal fallback
        self.sprint = cfg.get("sprint", "")
        self.cache_dir = Path(cfg["cache_dir"])
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.token_log = Path(cfg["token_log"])
        self.token_log.parent.mkdir(parents=True, exist_ok=True)
        self.cache_hits = 0
        self.api_calls = 0
        self.input_tokens = 0     # tokens of the uncached (paid) calls made by this client
        self.output_tokens = 0
        self._client = None
        key = {"anthropic": "ANTHROPIC_API_KEY", "groq": "GROQ_API_KEY"}.get(self.provider)
        if self.provider not in ("anthropic", "groq"):
            # Add other backends here (e.g. Gemini) with the same extract_json contract.
            raise ValueError(f"Unsupported provider: {self.provider}")
        if cfg.get("cache_only"):
            pass   # never call the API: cached answers work, a new prompt raises MissingKeyError
        elif key and not os.environ.get(key):
            raise MissingKeyError(f"{key} is not set: add it to .env (provider "
                                  f"'{self.provider}' in config.yaml)")
        elif self.provider == "anthropic":
            import anthropic
            self._client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env
            self._retryable = (anthropic.RateLimitError, anthropic.APIConnectionError,
                               anthropic.InternalServerError)
        elif self.provider == "groq":
            import groq
            self._client = groq.Groq()  # reads GROQ_API_KEY from env
            self._retryable = (groq.RateLimitError, groq.APIConnectionError,
                               groq.InternalServerError)

    # ---------- public ----------
    def extract_json(self, system, user, tool_name, schema):
        """Return a dict matching `schema`. Cached on disk."""
        path = self.cache_path(system, user, schema)
        if path.exists():
            self.cache_hits += 1
            return json.loads(path.read_text(encoding="utf-8"))["result"]

        if self._client is None:
            raise MissingKeyError("this prompt is not in the cache and API calls are off "
                                  "(cache-only mode or no API key)")
        result, usage = self._with_retry(system, user, tool_name, schema)
        self.api_calls += 1
        self.input_tokens += usage["input_tokens"]
        self.output_tokens += usage["output_tokens"]
        path.write_text(json.dumps({"result": result, "model": self.model, "usage": usage}),
                        encoding="utf-8")
        self._log_tokens(usage)
        return result

    def cache_path(self, system, user, schema):
        key = hashlib.sha256(json.dumps(
            {"p": self.provider, "m": self.model, "t": self.temperature,
             "s": system, "u": user, "schema": schema}, sort_keys=True).encode()).hexdigest()
        return self.cache_dir / f"{key}.json"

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
        # Structured outputs (output_config.format) return JSON matching `schema`. Current
        # Opus/Sonnet models reject forced tool_choice, so no tool call is used.
        output_config = {"format": {"type": "json_schema", "schema": _strict(schema)}}
        if self.effort:
            output_config["effort"] = self.effort
        kwargs = dict(model=self.model, max_tokens=self.max_tokens, system=system,
                      messages=[{"role": "user", "content": user}], output_config=output_config)
        if self.fallbacks:  # on a policy refusal the API re-runs the request on a fallback model
            resp = self._client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks=self.fallbacks, **kwargs)
        else:
            resp = self._client.messages.create(**kwargs)
        if resp.stop_reason == "max_tokens":
            raise RuntimeError("Output truncated; raise llm.max_tokens")
        if resp.stop_reason == "refusal":
            cat = getattr(resp.stop_details, "category", None) if resp.stop_details else None
            raise RuntimeError(f"Model declined the request (category: {cat})")
        text = next(b.text for b in resp.content if b.type == "text")
        usage = {"input_tokens": resp.usage.input_tokens,
                 "output_tokens": resp.usage.output_tokens}
        return json.loads(text), usage

    def _call_groq(self, system, user, tool_name, schema):
        # JSON mode is more reliable than forced tool calls on Groq's open models,
        # which sometimes skip the tool call or emit broken JSON. Retry up to 3 times.
        import groq
        instructions = (system + "\n\nReturn ONLY a JSON object that matches this JSON schema, "
                        "with no other text:\n" + json.dumps(schema))
        usage = {"input_tokens": 0, "output_tokens": 0}
        last_err = None
        for _ in range(3):
            try:
                resp = self._client.chat.completions.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    temperature=0,
                    response_format={"type": "json_object"},
                    extra_body={"reasoning_effort": "low"},
                    messages=[{"role": "system", "content": instructions},
                              {"role": "user", "content": user}],
                )
            except groq.BadRequestError as e:  # e.g. json_validate_failed
                last_err = e
                continue
            usage["input_tokens"] += resp.usage.prompt_tokens
            usage["output_tokens"] += resp.usage.completion_tokens
            choice = resp.choices[0]
            if choice.finish_reason == "length":
                last_err = RuntimeError("output truncated; raise llm.max_tokens")
                continue
            try:
                return json.loads(choice.message.content or ""), usage
            except json.JSONDecodeError as e:
                last_err = e
        if usage["input_tokens"]:
            self._log_tokens(usage)  # still record tokens spent on failed attempts
        raise RuntimeError(f"no valid JSON after 3 attempts: {last_err}")

    def _log_tokens(self, usage):
        new = not self.token_log.exists()
        with open(self.token_log, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["timestamp", "sprint", "provider", "model",
                            "input_tokens", "output_tokens"])
            w.writerow([datetime.now(timezone.utc).isoformat(), self.sprint, self.provider,
                        self.model, usage["input_tokens"], usage["output_tokens"]])


def _strict(schema):
    """Copy of a JSON schema with additionalProperties: false on every object, as structured
    outputs require."""
    if isinstance(schema, dict):
        out = {k: _strict(v) for k, v in schema.items()}
        if out.get("type") == "object":
            out.setdefault("additionalProperties", False)
        if out.get("type") == "array":
            # Structured outputs accept only minItems 0/1 and no maxItems; the prompt states the
            # range and callers trim, so drop the bounds rather than fail the request.
            out.pop("maxItems", None)
            if out.get("minItems", 0) > 1:
                out.pop("minItems")
        return out
    if isinstance(schema, list):
        return [_strict(v) for v in schema]
    return schema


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