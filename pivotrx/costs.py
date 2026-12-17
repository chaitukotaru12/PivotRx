"""Levels, list prices and the running cost estimate for one analysis.

Prices are Anthropic's public list prices in US dollars (per million tokens), as of
December 2026. They are used only to estimate what a run costs; your bill is what
the Anthropic Console shows. Update PRICES if prices change.
"""

from __future__ import annotations

from dataclasses import dataclass

# Analysis levels: the model and effort each one uses.
LEVELS = {
    "standard": {"label": "Standard", "model": "claude-sonnet-5-5", "effort": "medium",
                 "max_cost": 1.50,
                 "blurb": "Claude Sonnet 5.5. Economical and right for most drugs."},
    "thorough": {"label": "Thorough", "model": "claude-opus-5-5", "effort": "high",
                 "max_cost": 4.00,
                 "blurb": "Claude Opus 5.5. Deeper reasoning for complex or contested "
                          "failures, at about two to three times the cost."},
}
DEFAULT_LEVEL = "standard"
CUSTOM_MODEL_MAX_COST = 4.00   # cap for a run on a model chosen by hand
WRAP_UP_SHARE = 0.75      # at this share of the cap, the agent is told to write its report

# $ per million tokens: input, output, 5-minute cache write, cache read.
PRICES = {
    "claude-opus-5-5":   (4.00, 20.00, 5.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    # Models the API may fall back to if a safety check declines a turn.
    "claude-opus-4-8":   (5.00, 25.00, 6.25, 0.50),
    "claude-sonnet-5":   (2.00, 10.00, 2.50, 0.20),
}
WEB_SEARCH_PRICE = 10.00 / 1000   # $ per web search


def default_cap(level: str | None, model: str | None = None) -> float:
    """The spending cap a run gets when none is given, in US dollars."""
    if level in LEVELS:
        return LEVELS[level]["max_cost"]
    return CUSTOM_MODEL_MAX_COST if model else LEVELS[DEFAULT_LEVEL]["max_cost"]


def prices_for(model: str | None) -> tuple[float, float, float, float]:
    """List prices for a model; unknown models are priced like Opus 5.5 (on the safe side)."""
    return PRICES.get(model or "", PRICES["claude-opus-5-5"])


def _get(obj, name: str) -> int:
    value = getattr(obj, name, None) if obj is not None else None
    return int(value or 0)


@dataclass
class Usage:
    """Tokens and searches added up over every request in one run."""
    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0
    web_searches: int = 0
    requests: int = 0
    cost: float = 0.0

    def add(self, usage, model: str | None) -> float:
        """Add one response's `usage`; returns that response's estimated cost."""
        if usage is None:
            return 0.0
        p_in, p_out, p_write, p_read = prices_for(model)
        fresh = _get(usage, "input_tokens")
        out = _get(usage, "output_tokens")
        write = _get(usage, "cache_creation_input_tokens")
        read = _get(usage, "cache_read_input_tokens")
        # One-hour cache writes cost 2x input rather than 1.25x.
        write_1h = _get(getattr(usage, "cache_creation", None), "ephemeral_1h_input_tokens")
        searches = _get(getattr(usage, "server_tool_use", None), "web_search_requests")
        cost = (fresh * p_in + out * p_out + (write - write_1h) * p_write
                + write_1h * 2 * p_in + read * p_read) / 1_000_000 + searches * WEB_SEARCH_PRICE
        self.input_tokens += fresh
        self.output_tokens += out
        self.cache_write_tokens += write
        self.cache_read_tokens += read
        self.web_searches += searches
        self.requests += 1
        self.cost += cost
        return cost

    @property
    def prompt_tokens(self) -> int:
        return self.input_tokens + self.cache_write_tokens + self.cache_read_tokens

    @property
    def cached_share(self) -> float:
        """Share of prompt tokens that were read from the cache (0 to 1)."""
        return self.cache_read_tokens / self.prompt_tokens if self.prompt_tokens else 0.0

    def summary(self) -> str:
        return (f"estimated cost ${self.cost:.2f} (list prices; {self.requests} requests, "
                f"{self.prompt_tokens:,} prompt tokens of which {self.cached_share:.0%} from cache, "
                f"{self.output_tokens:,} output tokens, {self.web_searches} web searches)")
