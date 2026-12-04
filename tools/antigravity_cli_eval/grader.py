# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Stdlib-only Gemini rubric grader supporting Gemini API and Vertex AI.

Evaluates multi-turn agent transcripts against synthesized EGM scenario rubrics
using structured JSON output over either the Gemini Developer API
(`generativelanguage.googleapis.com`) or Vertex AI
(`aiplatform.googleapis.com`).
"""

from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import re
import subprocess
import threading
import time
from typing import Any, Callable, Sequence
import urllib.error
import urllib.parse
import urllib.request

SUPPORTED_BACKENDS = frozenset({"gemini-api", "vertex"})
DEFAULT_BACKEND = "gemini-api"
DEFAULT_PROJECT_ID = "egm-triage-bot-247926"
DEFAULT_LOCATION = "global"
DEFAULT_JUDGE_MODEL = "gemini-3.1-pro-preview"
DEFAULT_HTTP_TIMEOUT_SECONDS = 120
DEFAULT_TOKEN_CACHE_TTL_SECONDS = 300

_FENCE_RE = re.compile(
    r"^```(?:json)?\s*\n?(.*?)\n?```\s*$", re.IGNORECASE | re.DOTALL
)

_TOKEN_LOCK = threading.Lock()
_TOKEN_CACHE: tuple[str, float] | None = None

_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "verdict": {
            "type": "STRING",
            "enum": ["satisfied", "unsatisfied"],
        },
        "explanation": {
            "type": "STRING",
        },
    },
    "required": ["verdict", "explanation"],
}


@dataclasses.dataclass
class GradeResult:
  """Structured outcome returned by the Gemini rubric judge."""

  verdict: str
  explanation: str
  input_tokens: int = 0
  output_tokens: int = 0
  total_tokens: int = 0


def clear_vertex_token_cache() -> None:
  """Clears the in-process Vertex AI OAuth token cache."""
  global _TOKEN_CACHE
  with _TOKEN_LOCK:
    _TOKEN_CACHE = None


def resolve_vertex_access_token(
    *, cache_ttl_seconds: int = DEFAULT_TOKEN_CACHE_TTL_SECONDS
) -> str:
  """Resolves a GCP OAuth bearer token with thread-safe TTL caching."""
  global _TOKEN_CACHE

  token_file = os.environ.get("CLOUDSDK_AUTH_ACCESS_TOKEN_FILE", "").strip()
  if token_file:
    token_path = pathlib.Path(token_file)
    if token_path.is_file():
      token = token_path.read_text(encoding="utf-8").strip()
      if token:
        return token

  for env_key in ("GOOGLE_OAUTH_ACCESS_TOKEN", "GCP_ACCESS_TOKEN"):
    token = os.environ.get(env_key, "").strip()
    if token:
      return token

  with _TOKEN_LOCK:
    now = time.monotonic()
    if _TOKEN_CACHE is not None and _TOKEN_CACHE[1] > now:
      return _TOKEN_CACHE[0]

    for cmd in (
        ["gcloud", "auth", "application-default", "print-access-token"],
        ["gcloud", "auth", "print-access-token"],
    ):
      try:
        proc = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
        )
      except (OSError, subprocess.SubprocessError):
        continue
      token = proc.stdout.strip()
      if token:
        if cache_ttl_seconds > 0:
          _TOKEN_CACHE = (token, time.monotonic() + cache_ttl_seconds)
        return token

  raise RuntimeError(
      "Unable to resolve GCP OAuth access token for Vertex AI grading. "
      "Run `gcloud auth application-default login` or set GCP_ACCESS_TOKEN."
  )


def resolve_gemini_api_key() -> str:
  """Resolves a Gemini Developer API key from standard environment variables."""
  for env_key in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
    key = os.environ.get(env_key, "").strip()
    if key:
      return key
  raise RuntimeError(
      "GEMINI_API_KEY is required when judge backend 'gemini-api' is selected."
  )


def build_generate_content_url(
    *,
    backend: str,
    model: str,
    project_id: str = DEFAULT_PROJECT_ID,
    location: str = DEFAULT_LOCATION,
) -> str:
  """Constructs the generateContent REST endpoint URL for the chosen backend."""
  if backend not in SUPPORTED_BACKENDS:
    supported = ", ".join(sorted(SUPPORTED_BACKENDS))
    raise ValueError(
        f"Unsupported judge backend {backend!r}; expected one of: {supported}."
    )
  encoded_model = urllib.parse.quote(model, safe="")
  if backend == "vertex":
    if not project_id.strip():
      raise ValueError("project_id is required when judge backend='vertex'.")
    encoded_project = urllib.parse.quote(project_id, safe="")
    encoded_location = urllib.parse.quote(location, safe="")
    host = (
        "aiplatform.googleapis.com"
        if location == "global"
        else f"{location}-aiplatform.googleapis.com"
    )
    return (
        f"https://{host}/v1/projects/{encoded_project}/locations/"
        f"{encoded_location}/publishers/google/models/"
        f"{encoded_model}:generateContent"
    )
  return (
      "https://generativelanguage.googleapis.com/v1beta/models/"
      f"{encoded_model}:generateContent"
  )


def format_grading_prompt(
    rubric_text: str, turns: Sequence[tuple[str, str]]
) -> str:
  """Formats the rubric and multi-turn transcript for the judge model."""
  transcript_blocks: list[str] = []
  for idx, (user_input, assistant_response) in enumerate(turns, start=1):
    transcript_blocks.append(
        f"### Turn {idx}\n"
        f"**User:**\n{user_input}\n\n"
        f"**Assistant:**\n{assistant_response}"
    )
  transcript = "\n\n".join(transcript_blocks) or "(empty transcript)"
  return (
      "You are an impartial, strict evaluator grading an AI assistant "
      "transcript against a behavioral rubric.\n"
      "Evaluate whether the assistant satisfied every requirement in the "
      "rubric across all turns.\n"
      'Respond with JSON matching {"verdict": "satisfied" | "unsatisfied", '
      '"explanation": "..."}.\n'
      "Keep the explanation concise (1-3 sentences) and cite specific evidence "
      "from the transcript.\n\n"
      "## Rubric\n\n"
      f"{rubric_text}\n\n"
      "## Transcript\n\n"
      f"{transcript}\n"
  )


def _strip_markdown_fences(text: str) -> str:
  """Strips optional surrounding Markdown code fences from model JSON output."""
  stripped = text.strip()
  match = _FENCE_RE.match(stripped)
  if match:
    return match.group(1).strip()
  return stripped


class GeminiRubricGrader:
  """Calls Gemini Developer API or Vertex AI to grade scenario transcripts."""

  def __init__(
      self,
      *,
      backend: str = DEFAULT_BACKEND,
      model: str = DEFAULT_JUDGE_MODEL,
      project_id: str = DEFAULT_PROJECT_ID,
      location: str = DEFAULT_LOCATION,
      timeout_seconds: int = DEFAULT_HTTP_TIMEOUT_SECONDS,
      access_token_provider: Callable[[], str] | None = None,
      api_key: str | None = None,
      opener: Callable[..., Any] | None = None,
  ) -> None:
    if backend not in SUPPORTED_BACKENDS:
      supported = ", ".join(sorted(SUPPORTED_BACKENDS))
      raise ValueError(
          f"Unsupported judge backend {backend!r}; expected one of: {supported}."
      )
    self.backend = backend
    self.model = model
    self.project_id = project_id
    self.location = location
    self.timeout_seconds = timeout_seconds
    self._access_token_provider = (
        access_token_provider or resolve_vertex_access_token
    )
    self._api_key = api_key
    self._opener = opener or urllib.request.urlopen

  def _auth_headers(self) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if self.backend == "vertex":
      token = self._access_token_provider()
      headers["Authorization"] = f"Bearer {token}"
    else:
      key = self._api_key or resolve_gemini_api_key()
      headers["x-goog-api-key"] = key
    return headers

  def grade(
      self, rubric_text: str, turns: Sequence[tuple[str, str]]
  ) -> GradeResult:
    """Grades a multi-turn transcript against rubric_text."""
    url = build_generate_content_url(
        backend=self.backend,
        model=self.model,
        project_id=self.project_id,
        location=self.location,
    )
    prompt = format_grading_prompt(rubric_text, turns)
    payload: dict[str, Any] = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
            "responseSchema": _RESPONSE_SCHEMA,
        },
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=self._auth_headers(),
        method="POST",
    )

    try:
      with self._opener(request, timeout=self.timeout_seconds) as resp:
        raw_body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
      detail = ""
      try:
        detail = exc.read().decode("utf-8", errors="ignore")[:300]
      except OSError:
        detail = str(exc)
      return GradeResult(
          verdict="error",
          explanation=f"Judge HTTP {exc.code}: {detail}",
      )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
      return GradeResult(
          verdict="error",
          explanation=f"Judge transport error: {exc}",
      )

    return _parse_grade_response(raw_body)


def _parse_grade_response(raw_body: str) -> GradeResult:
  """Defensively parses a generateContent JSON payload into a GradeResult."""
  try:
    data = json.loads(raw_body)
  except json.JSONDecodeError as exc:
    return GradeResult(
        verdict="error",
        explanation=f"Judge returned non-JSON body: {exc}",
    )

  if not isinstance(data, dict):
    return GradeResult(
        verdict="error",
        explanation="Judge response payload was not a JSON object.",
    )

  usage = data.get("usageMetadata")
  usage_dict = usage if isinstance(usage, dict) else {}
  input_tokens = int(usage_dict.get("promptTokenCount", 0) or 0)
  output_tokens = int(usage_dict.get("candidatesTokenCount", 0) or 0)
  total_tokens = int(
      usage_dict.get("totalTokenCount", input_tokens + output_tokens) or 0
  )

  candidates = data.get("candidates")
  if not isinstance(candidates, list) or not candidates:
    return GradeResult(
        verdict="error",
        explanation="Judge response contained no candidates.",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )

  first_candidate = candidates[0]
  if not isinstance(first_candidate, dict):
    return GradeResult(
        verdict="error",
        explanation="Judge response candidate was not a JSON object.",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )

  content = first_candidate.get("content")
  if not isinstance(content, dict):
    finish_reason = first_candidate.get("finishReason", "unknown")
    return GradeResult(
        verdict="error",
        explanation=(
            "Judge response candidate contained no content "
            f"(finishReason={finish_reason})."
        ),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )

  parts = content.get("parts")
  if not isinstance(parts, list):
    return GradeResult(
        verdict="error",
        explanation="Judge response content contained no parts list.",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )

  text = "".join(
      str(part.get("text", ""))
      for part in parts
      if isinstance(part, dict) and part.get("text") is not None
  ).strip()
  if not text:
    return GradeResult(
        verdict="error",
        explanation="Judge response candidate contained no text.",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )

  cleaned_text = _strip_markdown_fences(text)
  try:
    parsed = json.loads(cleaned_text)
  except json.JSONDecodeError as exc:
    return GradeResult(
        verdict="error",
        explanation=f"Judge text was not valid JSON: {exc}",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )

  if not isinstance(parsed, dict):
    return GradeResult(
        verdict="error",
        explanation="Judge JSON response was not an object.",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )

  verdict = str(parsed.get("verdict", "")).strip().lower()
  if verdict not in ("satisfied", "unsatisfied"):
    return GradeResult(
        verdict="error",
        explanation=f"Judge returned unexpected verdict: {verdict!r}",
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )
  explanation = str(parsed.get("explanation", "")).strip()
  return GradeResult(
      verdict=verdict,
      explanation=explanation,
      input_tokens=input_tokens,
      output_tokens=output_tokens,
      total_tokens=total_tokens,
  )
