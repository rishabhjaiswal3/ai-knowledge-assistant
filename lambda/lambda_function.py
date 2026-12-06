import json
import logging
import os
import re
import ssl
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote_plus, urlparse

import boto3
import pg8000.native  # pure Python: works on any Lambda Python version, no libpq needed
import pymupdf
from botocore.config import Config

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def load_secrets():
    """Read config from AWS Secrets Manager once per cold start (cached for warm invocations).

    The only Lambda env var needed is SECRET_ID (secret name or ARN). The secret is JSON:
    {"DATABASE_URL": "...", "BUCKET_NAME": "...", "EMBEDDING_MODEL_ID": "..."}
    """
    secret_id = os.environ["SECRET_ID"]
    raw = boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)["SecretString"]
    return json.loads(raw)


SECRETS = load_secrets()
BUCKET_NAME = SECRETS["BUCKET_NAME"]
DATABASE_URL = SECRETS["DATABASE_URL"]
MODEL_ID = SECRETS.get("EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0")
DIMENSIONS = 1024        # must match chunks.embedding vector(1024)
MAX_PAGES = 20
MAX_BYTES = 10 * 1024 * 1024
CHUNK_SIZE = 2000        # ~500 tokens
CHUNK_OVERLAP = 300

s3 = boto3.client("s3")
bedrock = boto3.client("bedrock-runtime", config=Config(retries={"max_attempts": 6, "mode": "adaptive"}))

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
KEY_PATTERN = re.compile(rf"^orgs/({UUID})/({UUID})\.pdf$")


class DocumentError(Exception):
    """Problem with the PDF itself → mark failed, don't retry."""


def lambda_handler(event, context):
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])
        match = KEY_PATTERN.match(key)
        if bucket != BUCKET_NAME or not match:
            logger.warning("Ignored %s/%s", bucket, key)
            continue
        process(bucket, key, uuid.UUID(match[1]), uuid.UUID(match[2]))
    return {"ok": True}


def connect():
    """Open a Postgres connection from DATABASE_URL (Neon needs SSL)."""
    url = urlparse(DATABASE_URL)
    return pg8000.native.Connection(
        user=url.username,
        password=url.password,
        host=url.hostname,
        port=url.port or 5432,
        database=url.path.lstrip("/"),
        ssl_context=ssl.create_default_context(),
        timeout=30,
    )


def process(bucket, key, org_id, document_id):
    conn = connect()
    try:
        _process(conn, bucket, key, org_id, document_id)
    finally:
        conn.close()


def _process(conn, bucket, key, org_id, document_id):
    rows = conn.run("SELECT org_id, filename FROM documents WHERE id = :id", id=document_id)
    row = rows[0] if rows else None
    if row is None:
        logger.info("Document %s was deleted, skipping", document_id)
        return
    if row[0] != org_id:  # tenant safety: never write chunks into another org
        logger.error("Org mismatch for %s, refusing", key)
        return
    filename = row[1]
    set_status(conn, document_id, "processing")

    try:
        if s3.head_object(Bucket=bucket, Key=key)["ContentLength"] > MAX_BYTES:
            raise DocumentError("File exceeds 10 MB")
        pdf_bytes = s3.get_object(Bucket=bucket, Key=key)["Body"].read()

        pages = extract_pages(pdf_bytes)
        chunks = chunk_pages(pages)
        texts = [f"{filename} — page {page}\n{text}" for page, text in chunks]
        with ThreadPoolExecutor(max_workers=4) as pool:
            vectors = list(pool.map(embed, texts))

        # One transaction: replace old chunks (safe on retries) and mark ready.
        conn.run("BEGIN")
        try:
            conn.run("DELETE FROM chunks WHERE document_id = :doc", doc=document_id)
            for i, ((page, text), vector) in enumerate(zip(chunks, vectors)):
                conn.run(
                    "INSERT INTO chunks (id, org_id, document_id, page_number, chunk_index, text, embedding)"
                    " VALUES (:id, :org, :doc, :page, :idx, :text, CAST(:vec AS vector))",
                    id=uuid.uuid4(), org=org_id, doc=document_id, page=page, idx=i, text=text, vec=str(vector),
                )
            conn.run("UPDATE documents SET status = 'ready', error = NULL WHERE id = :doc", doc=document_id)
            conn.run("COMMIT")
        except Exception:
            conn.run("ROLLBACK")
            raise
        logger.info("Document %s ready: %d pages, %d chunks", document_id, len(pages), len(chunks))

    except DocumentError as exc:
        set_status(conn, document_id, "failed", str(exc))
        logger.warning("Document %s failed: %s", document_id, exc)

    except Exception:
        set_status(conn, document_id, "failed", "Processing failed, retrying automatically")
        logger.exception("Document %s error", document_id)
        raise  # Lambda retries async invocations (2x)


def set_status(conn, document_id, status, error=None):
    conn.run("UPDATE documents SET status = :s, error = :e WHERE id = :id", s=status, e=error, id=document_id)


def extract_pages(pdf_bytes):
    """[(page_number, text)] with 1-based page numbers; empty pages dropped."""
    try:
        pdf = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise DocumentError("Invalid PDF") from exc
    with pdf:
        if pdf.needs_pass:
            raise DocumentError("Password-protected PDFs are not supported")
        if pdf.page_count > MAX_PAGES:
            raise DocumentError(f"PDF has {pdf.page_count} pages; max is {MAX_PAGES}")
        pages = [(i + 1, clean(page.get_text())) for i, page in enumerate(pdf)]
    pages = [(n, t) for n, t in pages if t]
    if not pages:
        raise DocumentError("No text found in PDF — is it a scanned image?")
    return pages


def clean(text):
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)   # re-join hyphenated words
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_pages(pages):
    """[(page_number, chunk_text)] — ~CHUNK_SIZE chars, overlapping, never crossing a page."""
    chunks = []
    for page, text in pages:
        start = 0
        while start < len(text):
            end = min(start + CHUNK_SIZE, len(text))
            if end < len(text):  # cut at a sentence or word boundary
                cut = max(text.rfind(". ", start, end), text.rfind("\n", start, end))
                end = cut + 1 if cut > start + CHUNK_SIZE // 2 else (text.rfind(" ", start, end) + 1 or end)
            chunk = text[start:end].strip()
            if chunk:
                chunks.append((page, chunk))
            if end >= len(text):
                break
            start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks


def embed(text):
    response = bedrock.invoke_model(
        modelId=MODEL_ID,
        body=json.dumps({"inputText": text, "dimensions": DIMENSIONS, "normalize": True}),
    )
    return json.loads(response["body"].read())["embedding"]
