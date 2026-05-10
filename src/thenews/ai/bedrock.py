from __future__ import annotations

import json
import logging
import os
import random
import re
import time
from typing import Any

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    NoCredentialsError,
    PartialCredentialsError,
    ProfileNotFound,
)

from ..models import Article
from ..storage.files import Storage


class CredentialsError(RuntimeError):
    """Credenciais AWS ausentes ou inválidas."""

logger = logging.getLogger(__name__)

DEFAULT_MODEL_ID = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
RETRYABLE_ERRORS = {"ThrottlingException", "ServiceUnavailableException", "ModelTimeoutException"}

DIGEST_SUMMARY_TEMPLATE = """Você recebe um digest de notícias organizado por tópicos.

{topics_text}

Devolva APENAS um JSON válido com este formato exato (sem texto antes ou depois):
{{
  "headline": "<frase de até 18 palavras resumindo o dia>",
  "key_points": ["ponto 1", "ponto 2", "ponto 3", "ponto 4", "ponto 5"],
  "topic_summaries": [
    {{"topic": "<nome do tópico>", "summary": "<1-2 frases sobre o que aconteceu neste tópico>"}}
  ]
}}

Regras:
- "headline": frase jornalística de até 18 palavras em português do Brasil, sem aspas.
- "key_points": entre 5 e 7 pontos, cada um com no máximo 30 palavras, fatos concretos em português.
- "topic_summaries": um objeto por tópico recebido, mesmos nomes exatos. 1-2 frases objetivas.
- Responda SOMENTE o JSON, sem markdown, sem explicações.
"""

PROMPT_TEMPLATE = """Você recebe um artigo de notícia e um tópico de interesse.

Tópico: {topic}
Título: {title}
Fonte: {source}
Resumo bruto (do feed): {raw}

Devolva APENAS um JSON válido com este formato exato (sem texto antes ou depois):
{{
  "summary": ["bullet 1", "bullet 2", "bullet 3"],
  "relevance": <inteiro de 0 a 10>
}}

Regras:
- "summary": 3 bullets em português do Brasil, cada um com no máximo 25 palavras, focados no fato concreto.
- "relevance": quão relevante o artigo é para o tópico "{topic}" (0 = nada relevante, 10 = altamente relevante).
- Se o resumo bruto estiver vazio ou irrelevante, infira a partir do título e dê uma relevância conservadora.
"""


class BedrockClient:
    def __init__(
        self,
        *,
        region: str | None = None,
        model_id: str | None = None,
        storage: Storage | None = None,
        max_retries: int = 3,
    ) -> None:
        region = region or os.environ.get("AWS_REGION", "us-east-1")
        self.model_id = model_id or os.environ.get("BEDROCK_MODEL_ID", DEFAULT_MODEL_ID)
        self.storage = storage
        self.max_retries = max_retries
        boto_config = BotoConfig(
            retries={"max_attempts": 1, "mode": "standard"},
            read_timeout=60,
            connect_timeout=10,
        )
        self.client = boto3.client("bedrock-runtime", region_name=region, config=boto_config)
        verify_aws_credentials(region)

    def summarize_and_score(self, article: Article) -> dict[str, Any]:
        if self.storage:
            cached = self.storage.cache_get(article.hash)
            if cached:
                return cached

        prompt = PROMPT_TEMPLATE.format(
            topic=article.topic,
            title=article.title,
            source=article.source,
            raw=(article.raw_summary or "").strip() or "(sem resumo)",
        )

        body = json.dumps(
            {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 400,
                "temperature": 0.2,
                "messages": [{"role": "user", "content": prompt}],
            }
        )

        text = self._invoke_with_retry(body)
        parsed = _parse_response(text)

        if self.storage:
            self.storage.cache_set(article.hash, parsed)
        return parsed

    def summarize_digest(self, topics: list[dict]) -> dict[str, Any]:
        """topics = [{"topic": str, "articles": [{"title": str, "ai_summary": list[str], "relevance": float}]}]"""
        lines: list[str] = []
        for t in topics:
            lines.append(f"## Tópico: {t['topic']}")
            for a in t.get("articles", []):
                lines.append(f"  - {a['title']}")
                for bullet in (a.get("ai_summary") or [])[:2]:
                    lines.append(f"    • {bullet}")
        topics_text = "\n".join(lines)

        prompt = DIGEST_SUMMARY_TEMPLATE.format(topics_text=topics_text)
        body = json.dumps(
            {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 900,
                "temperature": 0.3,
                "messages": [{"role": "user", "content": prompt}],
            }
        )
        text = self._invoke_with_retry(body)
        return _parse_digest_summary(text, topics)

    def _invoke_with_retry(self, body: str) -> str:
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = self.client.invoke_model(modelId=self.model_id, body=body)
                payload = json.loads(resp["body"].read())
                # Anthropic Messages API on Bedrock returns content blocks
                content = payload.get("content") or []
                for block in content:
                    if block.get("type") == "text":
                        return block.get("text", "")
                return ""
            except ClientError as e:
                code = e.response.get("Error", {}).get("Code", "")
                if code in RETRYABLE_ERRORS and attempt < self.max_retries:
                    backoff = (2 ** (attempt - 1)) + random.random()
                    logger.warning("Bedrock %s — retry %d em %.1fs", code, attempt, backoff)
                    time.sleep(backoff)
                    continue
                raise


def verify_aws_credentials(region: str) -> dict[str, str]:
    """Valida credenciais AWS via STS get_caller_identity. Levanta CredentialsError se falhar."""
    try:
        sts = boto3.client("sts", region_name=region)
        identity = sts.get_caller_identity()
    except (NoCredentialsError, PartialCredentialsError) as e:
        raise CredentialsError(
            "Credenciais AWS não encontradas. Configure AWS_PROFILE ou "
            "AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY em .env, ou use a UI "
            "para configurar credenciais."
        ) from e
    except ProfileNotFound as e:
        raise CredentialsError(
            f"AWS profile não encontrado: {e}. "
            f"Verifique AWS_PROFILE em .env ou ~/.aws/credentials."
        ) from e
    except ClientError as e:
        code = e.response.get("Error", {}).get("Code", "Unknown")
        msg = e.response.get("Error", {}).get("Message", str(e))
        raise CredentialsError(
            f"Credenciais AWS inválidas ({code}): {msg}. "
            f"Se a chave foi exposta publicamente, ela pode ter sido auto-quarentenada — "
            f"rotacione no console IAM."
        ) from e
    except BotoCoreError as e:
        raise CredentialsError(f"Erro do botocore validando credenciais: {e}") from e
    return {
        "account": identity.get("Account", ""),
        "arn": identity.get("Arn", ""),
        "user_id": identity.get("UserId", ""),
    }


def _parse_digest_summary(text: str, topics: list[dict]) -> dict[str, Any]:
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        logger.warning("Resposta não-JSON do Bedrock (digest summary): %r", text[:200])
        data = {}

    headline = str(data.get("headline") or "Resumo do dia").strip()

    raw_points = data.get("key_points") or []
    key_points = [str(p).strip().lstrip("-•").strip() for p in raw_points if str(p).strip()][:7]

    raw_ts = data.get("topic_summaries") or []
    topic_names = [t["topic"] for t in topics]
    topic_summaries = []
    for ts in raw_ts:
        name = str(ts.get("topic", "")).strip()
        summary = str(ts.get("summary", "")).strip()
        if name and summary:
            topic_summaries.append({"topic": name, "summary": summary})
    # fill missing topics with empty so frontend always has all topics
    present = {ts["topic"] for ts in topic_summaries}
    for name in topic_names:
        if name not in present:
            topic_summaries.append({"topic": name, "summary": ""})

    return {"headline": headline, "key_points": key_points, "topic_summaries": topic_summaries}


def _parse_response(text: str) -> dict[str, Any]:
    text = text.strip()
    # extrai o primeiro bloco JSON encontrado (modelo às vezes adiciona texto)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        logger.warning("Resposta não-JSON do Bedrock: %r", text[:200])
        return {"summary": [], "relevance": 0}

    summary = data.get("summary") or []
    if isinstance(summary, str):
        summary = [s.strip() for s in summary.split("\n") if s.strip()]
    summary = [str(s).strip().lstrip("-•").strip() for s in summary][:5]

    try:
        relevance = float(data.get("relevance", 0))
    except (TypeError, ValueError):
        relevance = 0.0
    relevance = max(0.0, min(10.0, relevance))

    return {"summary": summary, "relevance": relevance}
