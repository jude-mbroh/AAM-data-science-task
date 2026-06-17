"""
gemini_client.py
----------------
This is a wrapper around the ``google-genai`` SDK with token reduction strategies
to stay within the free-tier limit.

Token reduction strategies used here
(Suggested by AI agents after I ran into issues with the 429 error code [too many requests])
-------------------------------------
1. Compressed repo format — each repo is one short line (~10-15 tokens)
   rather than a verbose key:value string.
2. History truncation — only the last ``MAX_HISTORY_TURNS`` conversation
   turns are sent; old turns are dropped.  This prevents the conversation
   history from growing without bound and consuming tokens each request.
3. Retry with backoff — on a 429 the ``Retry-After``-equivalent delay is
   parsed from the error and honoured before retrying.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Optional

from google import genai
from google.genai import types
from dotenv import load_dotenv

from github_analyser.scraper import Repository


# ---------------------------------------------------------------------------
# Load .env from project root
# ---------------------------------------------------------------------------
# src/github_analyser/gemini_client.py → parents[2] = project root
_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(_ENV_PATH, override=True) # The override argument allows the GEMINI_API_KEY environment variable to be switched out between runs

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_MODEL             = "gemini-3.5-flash"
_MAX_RETRIES       = 3
_RETRY_BASE        = 60.0   # seconds — respect the API's retry window
_MAX_HISTORY_TURNS = 4      # keep last 4 user+model pairs = 8 Content objects


class GeminiClient:
    """
    Gemini chat client for use within constraints of the free-tier limit.

    Parameters
    ----------
    repositories : list[Repository]
        Repos to use as AI context.
    api_key : str | None
        Explicit key override; falls back to ``GEMINI_API_KEY`` env var.

    Raises
    ------
    EnvironmentError
        If no API key is found.
    """

    def __init__(
        self,
        repositories: list[Repository],
        api_key: Optional[str] = None,
    ) -> None:
        key = api_key or os.getenv("GEMINI_API_KEY")
        if not key:
            raise EnvironmentError(
                "No Gemini API key found.\n\n"
                "Steps to fix:\n"
                "  1. Copy .env.example → .env  (project root folder)\n"
                "  2. Open .env and set GEMINI_API_KEY=<your_key>\n"
                "  3. Free key: https://aistudio.google.com/app/apikey"
            )

        self._client        = genai.Client(api_key=key)
        self._system_prompt = self._build_system_prompt(repositories)
        self._history: list[types.Content] = []

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def send_message(self, message: str) -> str:
        """
        Send message and return the model's reply.

        History is automatically trimmed to ``_MAX_HISTORY_TURNS`` turns
        before each request to control token usage.

        Retries on 429 by waiting for the duration the API specifies.
        """
        self._history.append(
            types.Content(role="user", parts=[types.Part(text=message)])
        )
        reply = self._generate_with_retry()
        self._history.append(
            types.Content(role="model", parts=[types.Part(text=reply)])
        )
        return reply

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _trimmed_history(self) -> list[types.Content]:
        """
        Return at most the last ``_MAX_HISTORY_TURNS`` pairs of messages.

        Each 'turn' is one user message + one model reply = 2 Content objects.
        Keeping this short is the primary strategy for staying under the tokens per minute (TPM) cap.
        """
        max_items = _MAX_HISTORY_TURNS * 2
        return self._history[-max_items:]

    def _generate_with_retry(self) -> str:
        """
        Call the API, honouring the retry delay from the 429 response body.

        The API embeds the exact number of seconds to wait in the error
        message (e.g. "Please retry in 40.8s").  So, parsing and using this
        value is more reliable than a fixed backoff.
        """
        last_exc: Optional[Exception] = None

        for attempt in range(_MAX_RETRIES):
            try:
                response = self._client.models.generate_content(
                    model=_MODEL,
                    contents=self._trimmed_history(),
                    config=types.GenerateContentConfig(
                        system_instruction=self._system_prompt,
                        max_output_tokens=1024,  # Keep output tokens low too (I've set this arbitrarily, it can be increased if needed)
                        temperature=0.2, # also set arbitrarily (AI suggestion)
                    ),
                )
                return response.text or ""

            except Exception as exc:
                last_exc = exc
                error_str = str(exc)

                if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                    if attempt < _MAX_RETRIES - 1:
                        wait = self._parse_retry_delay(error_str)
                        time.sleep(wait)
                        continue
                raise

        raise last_exc  # type: ignore[misc]

    @staticmethod
    def _parse_retry_delay(error_str: str) -> float:
        """
        Extract the suggested retry delay from the API error message.

        The error body contains text like ``"Please retry in 40.8s"`` or
        ``"retryDelay": "55s"``.  We parse the first number found and add a
        small buffer.  Falls back to 65 seconds if no number is found.
        """
        match = re.search(r"retry[^\d]*(\d+(?:\.\d+)?)\s*s", error_str, re.IGNORECASE)
        if match:
            return float(match.group(1)) + 2.0  # small safety buffer
        return 65.0  # conservative fallback

    @staticmethod
    def _build_system_prompt(repositories: list[Repository]) -> str:
        """
        Build a compact system prompt.

        Format: ``index. name (lang) ★stars``
        This keeps each repo to a small number of tokens
        """
        repo_lines = "\n".join(
            # Short one-liner per repo — name, language, stars only
            f"{i}. {r.name} ({r.language or '?'}) ★{r.stars}"
            + (f" — {r.description[:60]}" if r.description else "")
            for i, r in enumerate(repositories, start=1)
        )

        return (
            "You are an internship recruitment assistant. Answer questions about the "
            "candidate's GitHub repos listed below. Be concise.\n\n"
            f"{repo_lines}"
        )
