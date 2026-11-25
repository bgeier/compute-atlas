"""Daily spend cap for paid LLM backends (LLM_PROVIDER=anthropic).

Every Anthropic response reports its token usage; this module prices it, keeps a running
total for the current UTC day in runs/spend.json, and refuses new calls once the total
reaches LLM_DAILY_BUDGET_USD. It is a soft cap: calls already in flight finish, so a
forecast can overshoot by a few cents. The hard cap is the spend limit on your Anthropic
Console workspace. Local models (Ollama) cost nothing and are never counted.
"""
from __future__ import annotations

import json
import logging
import threading
import time

from .config import CONFIG

log = logging.getLogger("pythia.budget")

# USD per million tokens (input, output), Claude API list prices.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}
_UNKNOWN = (4.00, 20.00)   # an unlisted model is priced like Opus, so the cap errs low
_LONG_PROMPT = 100_000     # Haiku 5.5 charges more above this many input tokens
_HAIKU_LONG = (0.50, 2.50)

_PATH = CONFIG.runs_dir / "spend.json"
_lock = threading.Lock()


class BudgetExceeded(RuntimeError):
    pass


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _load() -> dict:
    try:
        d = json.loads(_PATH.read_text())
        if d.get("date") == _today():
            return d
    except (OSError, ValueError):
        pass
    return {"date": _today(), "usd": 0.0, "input_tokens": 0, "output_tokens": 0, "calls": 0}


def cost(model: str, input_tokens: int, output_tokens: int) -> float:
    price = PRICES.get(model, _UNKNOWN)
    if model == "claude-haiku-5-5" and input_tokens > _LONG_PROMPT:
        price = _HAIKU_LONG
    return (input_tokens * price[0] + output_tokens * price[1]) / 1_000_000


def check() -> None:
    """Raise BudgetExceeded if today's spend has reached the cap (0 = no cap)."""
    cap = CONFIG.llm_daily_budget_usd
    if cap <= 0:
        return
    with _lock:
        spent = _load()["usd"]
    if spent >= cap:
        raise BudgetExceeded(
            f"daily LLM budget reached (${spent:.3f} of ${cap:.2f}); it resets at 00:00 UTC. "
            "Raise LLM_DAILY_BUDGET_USD to keep going.")


def record(model: str, input_tokens: int, output_tokens: int) -> None:
    usd = cost(model, input_tokens, output_tokens)
    with _lock:
        d = _load()
        d["usd"] = round(d["usd"] + usd, 6)
        d["input_tokens"] += input_tokens
        d["output_tokens"] += output_tokens
        d["calls"] += 1
        _PATH.parent.mkdir(exist_ok=True)
        _PATH.write_text(json.dumps(d))
    if CONFIG.llm_daily_budget_usd > 0 and d["usd"] >= CONFIG.llm_daily_budget_usd:
        log.warning("daily LLM budget reached: $%.4f of $%.2f", d["usd"], CONFIG.llm_daily_budget_usd)


def status() -> dict:
    with _lock:
        d = _load()
    return {**d, "budget_usd": CONFIG.llm_daily_budget_usd, "provider": CONFIG.llm_provider}
