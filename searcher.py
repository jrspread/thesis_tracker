import json
import os
import anthropic

# Use a model that supports web search
MODEL = "claude-sonnet-4-6"
MAX_SEARCH_QUERIES = 3


def _get_client() -> anthropic.Anthropic:
    token_file = os.environ.get("CLAUDE_SESSION_INGRESS_TOKEN_FILE")
    if token_file and os.path.exists(token_file):
        token = open(token_file).read().strip()
        # Session tokens use bearer auth, not x-api-key
        return anthropic.Anthropic(auth_token=token)
    return anthropic.Anthropic()


def run_search(ticker: str, thesis: str) -> dict:
    client = _get_client()

    system = """You are a rigorous investment analyst evaluating evidence for or against an investment thesis.
Your job:
1. Search for recent, factual news and data about the company
2. Classify each piece of evidence as CONFIRMING, DISPROVING, or NEUTRAL relative to the thesis
3. Provide an overall verdict and summary

For each search result you find, extract:
- title
- url
- snippet (key relevant quote or excerpt)
- published_date (if available)
- verdict: CONFIRMING | DISPROVING | NEUTRAL
- reasoning: one sentence explaining why

After gathering evidence, return a single JSON object:
{
  "evidence": [
    {
      "title": "...",
      "url": "...",
      "snippet": "...",
      "published_date": "...",
      "verdict": "CONFIRMING" | "DISPROVING" | "NEUTRAL",
      "reasoning": "..."
    }
  ],
  "overall_verdict": "BULLISH" | "BEARISH" | "MIXED" | "INSUFFICIENT",
  "summary": "2-3 sentence overall assessment of the thesis based on the evidence found"
}

Return ONLY the JSON object at the end, no other text."""

    user_prompt = f"""Research the following investment thesis and find confirming or disproving evidence.

TICKER: {ticker}
THESIS: {thesis}

Search for recent news, earnings reports, analyst commentary, and market data about {ticker} that relates to this thesis. Gather at least 5-8 pieces of evidence before forming your conclusion.

At the end, return the JSON summary of all evidence found."""

    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        system=system,
        tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": MAX_SEARCH_QUERIES}],
        messages=[{"role": "user", "content": user_prompt}],
    )

    # Extract the final text block which should contain the JSON
    final_text = ""
    for block in response.content:
        if hasattr(block, "text"):
            final_text = block.text.strip()

    # Strip markdown fences if present
    if "```" in final_text:
        parts = final_text.split("```")
        for part in parts:
            if part.startswith("json"):
                final_text = part[4:].strip()
                break
            elif part.strip().startswith("{"):
                final_text = part.strip()
                break

    # Find JSON object in the text
    start = final_text.find("{")
    end = final_text.rfind("}") + 1
    if start != -1 and end > start:
        final_text = final_text[start:end]

    try:
        result = json.loads(final_text)
    except json.JSONDecodeError:
        result = {
            "evidence": [],
            "overall_verdict": "INSUFFICIENT",
            "summary": "Could not parse analysis results.",
        }

    return result
