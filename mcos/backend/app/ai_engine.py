from __future__ import annotations
# ── Section 1: Dependency Installation ─────────────────────────────────────
import subprocess, sys

PACKAGES = [
    "google-generativeai",
    "chromadb",
    "Pillow",
    "python-dotenv",
    "sentence-transformers",
    "nltk",
    "tqdm",
    "requests",
]

# Note: In a notebook, this installs dependencies.
# for pkg in PACKAGES:
#     subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--quiet', pkg])
# print('All dependencies installed.')

# ── Section 2: Imports ───────────────────────────────────────────────────────

import io
import json
import logging
import os
import random
import re
import time
import uuid
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import google.generativeai as genai
import chromadb
from chromadb.config import Settings
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError
import nltk
from tqdm import tqdm

nltk.download('punkt', quiet=True)
nltk.download('punkt_tab', quiet=True)
from nltk.tokenize import sent_tokenize
import requests
from io import BytesIO

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s — %(message)s',
    datefmt='%H:%M:%S',
)
logger = logging.getLogger('mc_ops')
logger.info('Runtime initialised.')

GEMINI_CALL_COUNT: dict[str, int] = {}

def call_with_retry(fn, *args, max_attempts: int = 3, backoff_seconds: float = 2.0,
                     label: str = 'gemini_call', **kwargs):
    last_exc = None
    for attempt in range(1, max_attempts + 1):
        try:
            result = fn(*args, **kwargs)
            GEMINI_CALL_COUNT[label] = GEMINI_CALL_COUNT.get(label, 0) + 1
            return result
        except Exception as e:
            last_exc = e
            wait = backoff_seconds * (2 ** (attempt - 1))
            logger.warning(
                '%s attempt %d/%d failed: %s. Retrying in %.1fs...',
                label, attempt, max_attempts, e, wait,
            )
            if attempt < max_attempts:
                time.sleep(wait)
    logger.error('%s failed after %d attempts: %s', label, max_attempts, last_exc)
    raise last_exc

VISUAL_GUARD_DIRECTIVES = (
    'Professional corporate marketing aesthetic. '
    'Clean and modern. '
    'Minimal design. '
    'No cartoon, no meme, no fantasy, no illustration. '
    'No abstract art. '
    'Photographic or clean graphic design only. '
    'Marketing-ready composition. '
)

# ── Section 3: Google Drive Mount ───────────────────────────────────────────
ROOT = Path('./Algomojo_RAG')

FOLDERS = [
    ROOT / 'docs',
    ROOT / 'images',
    ROOT / 'generated' / 'posts',
    ROOT / 'generated' / 'images',
    ROOT / 'generated' / 'approved',
    ROOT / 'chroma',
    ROOT / 'config',
]

for folder in FOLDERS:
    folder.mkdir(parents=True, exist_ok=True)

logger.info('Drive mounted. Folder scaffold verified at %s', ROOT)

# ── Section 4: Configuration ─────────────────────────────────────────────────
@dataclass
class SystemConfig:
    gemini_api_key: str = ''
    gemini_model: str = 'gemini-2.5-flash'
    vision_model: str = 'gemini-2.5-flash'
    embedding_model: str = 'models/gemini-embedding-2'
    flux_model: str = 'black-forest-labs/FLUX.1-schnell'
    hf_token: str = ''

    root: Path = ROOT
    docs_dir: Path = ROOT / 'docs'
    images_dir: Path = ROOT / 'images'
    posts_dir: Path = ROOT / 'generated' / 'posts'
    generated_images_dir: Path = ROOT / 'generated' / 'images'
    approved_dir: Path = ROOT / 'generated' / 'approved'
    chroma_dir: Path = ROOT / 'chroma'
    config_dir: Path = ROOT / 'config'

    chunk_max_tokens: int = 400
    chunk_overlap_sentences: int = 1

    knowledge_top_k: int = 5
    style_top_k: int = 3
    feature_top_k: int = 10
    feature_discovery_top_k: int = 15

    default_tone: str = 'professional'
    default_brand_voice: str = 'authoritative, clear, trustworthy'

    retry_max_attempts: int = 3
    retry_backoff_seconds: float = 2.0

CFG = SystemConfig()
try:
    CFG.gemini_api_key = os.environ.get('GEMINI_API_KEY', '')
except Exception:
    pass

try:
    CFG.hf_token = os.environ.get('HF_TOKEN', '')
except Exception:
    pass

if CFG.gemini_api_key:
    genai.configure(api_key=CFG.gemini_api_key)

# ── Section 5: Data Models ───────────────────────────────────────────────────

@dataclass
class DocumentChunk:
    chunk_id: str
    source_file: str
    chunk_index: int
    total_chunks: int
    text: str
    inferred_category: str = ''
    char_count: int = 0
    def __post_init__(self):
        self.char_count = len(self.text)

@dataclass
class ImageStyleRecord:
    style_id: str
    source_file: str
    visual_style: str
    colour_usage: str
    layout_style: str
    headline_placement: str
    cta_style: str
    brand_tone: str
    marketing_theme: str
    raw_analysis: str
    analysed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class FeatureRecord:
    feature_id: str
    name: str
    summary: str
    source_files: list[str] = field(default_factory=list)
    discovered_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class BusinessEvent:
    event_id: str
    title: str
    description: str
    date: str
    target_audience: str
    priority: str = 'medium'
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class CampaignConcept:
    campaign_id: str
    topic: str
    core_message: str
    target_audience: str
    key_differentiators: list[str]
    brand_awareness_angle: str
    feature_name: str = ''
    feature_summary: str = ''
    event_id: str = ''
    source_files: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class ImagePrompt:
    prompt_id: str
    campaign_id: str
    prompt_text: str
    style_reference_ids: list[str]
    revision_history: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class PlatformContent:
    content_id: str
    campaign_id: str
    linkedin: str
    whatsapp: str
    x_twitter: str
    instagram: str
    email_subject: str
    email_body: str
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

@dataclass
class SchedulingSuggestion:
    platform: str
    suggested_date: str
    suggested_time: str
    reasoning: str

@dataclass
class CampaignPackage:
    package_id: str
    campaign_concept: dict
    image_prompt: dict
    platform_content: dict
    image_path: str
    knowledge_references: list[str]
    scheduling_suggestions: list[dict]
    status: str = 'pending_review'
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

# ── Section 6: ChromaDB ──────────────────────────────────────────────────────
class VectorStoreService:
    def __init__(self, persist_dir: Path):
        self._client = chromadb.PersistentClient(
            path=str(persist_dir),
            settings=Settings(anonymized_telemetry=False),
        )
        self._collections: dict[str, chromadb.Collection] = {}
        logger.info('ChromaDB initialised at %s', persist_dir)

    def get_or_create(self, name: str) -> chromadb.Collection:
        if name not in self._collections:
            self._collections[name] = self._client.get_or_create_collection(
                name=name,
                metadata={'hnsw:space': 'cosine'},
            )
        return self._collections[name]

    def collection_stats(self) -> dict[str, int]:
        return {name: col.count() for name, col in self._collections.items()}

VECTOR_STORE = VectorStoreService(CFG.chroma_dir)
KNOWLEDGE_COL = VECTOR_STORE.get_or_create('product_knowledge')
STYLE_COL = VECTOR_STORE.get_or_create('image_style_library')
FEATURE_COL = VECTOR_STORE.get_or_create('feature_library')

# ── Section 7: Knowledge Ingestion ──────────────────────────────────────────
class TextChunker:
    def __init__(self, max_tokens: int = 400, overlap_sentences: int = 1):
        self.max_tokens = max_tokens
        self.overlap = overlap_sentences

    @staticmethod
    def _rough_tokens(text: str) -> int:
        return len(text.split())

    def chunk(self, text: str) -> list[str]:
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
        chunks = []
        current_parts = []
        current_tokens = 0
        for para in paragraphs:
            para_tokens = self._rough_tokens(para)
            if current_tokens + para_tokens > self.max_tokens and current_parts:
                chunks.append(" ".join(current_parts))
                overlap = []
                if self.overlap > 0:
                    overlap = sent_tokenize(current_parts[-1])[-self.overlap:]
                current_parts = overlap.copy()
                current_tokens = sum(self._rough_tokens(x) for x in current_parts)
            current_parts.append(para)
            current_tokens += para_tokens
        if current_parts:
            chunks.append(" ".join(current_parts))
        return chunks if chunks else [text]

class KnowledgeIngestionService:
    SUPPORTED_EXTENSIONS = {".md", ".txt"}
    def __init__(self, collection: chromadb.Collection, cfg: SystemConfig):
        self._col = collection
        self._cfg = cfg
        self._chunker = TextChunker(cfg.chunk_max_tokens, cfg.chunk_overlap_sentences)
        self._manifest_path = cfg.config_dir / "knowledge_manifest.json"
        self._manifest = self._load_manifest()

    def _load_manifest(self) -> dict:
        if self._manifest_path.exists():
            try:
                with open(self._manifest_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _save_manifest(self) -> None:
        try:
            with open(self._manifest_path, "w", encoding="utf-8") as f:
                json.dump(self._manifest, f, indent=2)
        except Exception:
            pass

    def _already_ingested(self, path: Path) -> bool:
        entry = self._manifest.get(path.name)
        if not entry or entry.get("mtime") != path.stat().st_mtime:
            return False
        chunk_ids = entry.get("chunk_ids", [])
        if not chunk_ids:
            return False
        try:
            existing = self._col.get(ids=chunk_ids)
            return len(existing.get("ids", [])) == len(chunk_ids)
        except Exception:
            return False

    def _infer_category(self, filename: str, snippet: str) -> str:
        return "general"

    def _embed(self, texts: list[str]) -> list[list[float]]:
        result = call_with_retry(
            genai.embed_content,
            model=self._cfg.embedding_model,
            content=texts,
            task_type="retrieval_document",
            max_attempts=self._cfg.retry_max_attempts,
            backoff_seconds=self._cfg.retry_backoff_seconds,
            label="embed_content",
        )
        return result["embedding"]

    def ingest_file(self, path: Path) -> list[DocumentChunk]:
        if path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            return []
        if self._already_ingested(path):
            return []
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            return []
        raw_chunks = self._chunker.chunk(text)
        category = self._infer_category(path.name, raw_chunks[0])
        chunks = [
            DocumentChunk(
                chunk_id=f"{path.stem}__chunk_{idx}",
                source_file=path.name,
                chunk_index=idx,
                total_chunks=len(raw_chunks),
                text=chunk_text,
                inferred_category=category,
            )
            for idx, chunk_text in enumerate(raw_chunks)
        ]
        try:
            embeddings = self._embed([c.text for c in chunks])
        except Exception:
            return []
        self._col.upsert(
            ids=[c.chunk_id for c in chunks],
            embeddings=embeddings,
            documents=[c.text for c in chunks],
            metadatas=[
                {
                    "source_file": c.source_file,
                    "chunk_index": c.chunk_index,
                    "total_chunks": c.total_chunks,
                    "inferred_category": c.inferred_category,
                    "char_count": c.char_count,
                }
                for c in chunks
            ],
        )
        self._manifest[path.name] = {
            "mtime": path.stat().st_mtime,
            "chunk_ids": [c.chunk_id for c in chunks],
        }
        return chunks

    def ingest_directory(self, docs_dir: Path) -> list[DocumentChunk]:
        files = [
            f for f in docs_dir.rglob("*")
            if f.is_file() and f.suffix.lower() in self.SUPPORTED_EXTENSIONS
        ]
        all_chunks = []
        for file in tqdm(files, desc="Checking documents"):
            all_chunks.extend(self.ingest_file(file))
        self._save_manifest()
        return all_chunks

# ── Section 8: Image Style Ingestion ────────────────────────────────────────
STYLE_ANALYSIS_PROMPT = """
You are a senior marketing art director analysing a historical marketing image.
Provide a structured JSON analysis with exactly these keys:
{
  "visual_style": "<describe the overall visual style>",
  "colour_usage": "<describe dominant colours and colour strategy>",
  "layout_style": "<describe composition and layout>",
  "headline_placement": "<describe where/how text or headlines are positioned>",
  "cta_style": "<describe call-to-action treatment if present, else none>",
  "brand_tone": "<describe the emotional/brand tone>",
  "marketing_theme": "<describe the core marketing theme>"
}
Return ONLY valid JSON. No markdown fences, no explanation.
"""

class ImageStyleIngestionService:
    SUPPORTED_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.jfif'}
    def __init__(self, collection: chromadb.Collection, cfg: SystemConfig):
        self._col = collection
        self._cfg = cfg
        self._model = genai.GenerativeModel(cfg.vision_model)
        self._manifest_path = cfg.config_dir / 'image_manifest.json'
        self._manifest = self._load_manifest()

    def _load_manifest(self) -> dict:
        if self._manifest_path.exists():
            try:
                with open(self._manifest_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _save_manifest(self) -> None:
        try:
            with open(self._manifest_path, 'w', encoding='utf-8') as f:
                json.dump(self._manifest, f, indent=2)
        except Exception:
            pass

    def _already_analysed(self, path: Path) -> bool:
        entry = self._manifest.get(path.name)
        if not entry or entry.get('mtime') != path.stat().st_mtime:
            return False
        style_id = entry.get('style_id')
        if not style_id:
            return False
        try:
            existing = self._col.get(ids=[style_id])
            return len(existing.get('ids', [])) == 1
        except Exception:
            return False

    def _analyse_image(self, path: Path) -> dict:
        img = Image.open(path).convert('RGB')
        img.thumbnail((1024, 1024), Image.LANCZOS)
        response = call_with_retry(
            self._model.generate_content,
            [STYLE_ANALYSIS_PROMPT, img],
            max_attempts=self._cfg.retry_max_attempts,
            backoff_seconds=self._cfg.retry_backoff_seconds,
            label='vision',
        )
        raw = response.text.strip()
        raw = re.sub(r'^```[a-z]*\n?', '', raw, flags=re.MULTILINE)
        raw = re.sub(r'\n?```$', '', raw, flags=re.MULTILINE)
        return json.loads(raw)

    def ingest_image(self, path: Path) -> Optional[ImageStyleRecord]:
        if path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            return None
        if self._already_analysed(path):
            return None
        try:
            analysis = self._analyse_image(path)
        except Exception:
            return None
        style_id = f'style_{path.stem}'
        record = ImageStyleRecord(
            style_id=style_id,
            source_file=path.name,
            visual_style=analysis.get('visual_style', ''),
            colour_usage=analysis.get('colour_usage', ''),
            layout_style=analysis.get('layout_style', ''),
            headline_placement=analysis.get('headline_placement', ''),
            cta_style=analysis.get('cta_style', ''),
            brand_tone=analysis.get('brand_tone', ''),
            marketing_theme=analysis.get('marketing_theme', ''),
            raw_analysis=json.dumps(analysis),
        )
        style_document = (
            f'Visual style: {record.visual_style}. '
            f'Colours: {record.colour_usage}. '
            f'Layout: {record.layout_style}. '
            f'Headline: {record.headline_placement}. '
            f'CTA: {record.cta_style}. '
            f'Brand tone: {record.brand_tone}. '
            f'Theme: {record.marketing_theme}.'
        )
        self._col.upsert(
            ids=[style_id],
            documents=[style_document],
            metadatas=[asdict(record)],
        )
        self._manifest[path.name] = {'mtime': path.stat().st_mtime, 'style_id': style_id}
        return record

    def ingest_directory(self, images_dir: Path) -> list[ImageStyleRecord]:
        files = [f for f in images_dir.rglob('*')
                 if f.is_file() and f.suffix.lower() in self.SUPPORTED_EXTENSIONS]
        records: list[ImageStyleRecord] = []
        for f in tqdm(files, desc='Checking images'):
            rec = self.ingest_image(f)
            if rec:
                records.append(rec)
        self._save_manifest()
        return records

# ── Section 9: Retrieval Layer ───────────────────────────────────────────────
_QUERY_EMBED_CACHE: dict[str, list[float]] = {}

def embed_query(text: str) -> list[float]:
    if text in _QUERY_EMBED_CACHE:
        return _QUERY_EMBED_CACHE[text]
    result = call_with_retry(
        genai.embed_content,
        model=CFG.embedding_model,
        content=text,
        task_type='retrieval_query',
        max_attempts=CFG.retry_max_attempts,
        backoff_seconds=CFG.retry_backoff_seconds,
        label='embed_content',
    )
    embedding = result['embedding']
    _QUERY_EMBED_CACHE[text] = embedding
    return embedding

def retrieve_knowledge(query: str, top_k: int = None) -> list[dict]:
    k = top_k or CFG.knowledge_top_k
    if KNOWLEDGE_COL.count() == 0:
        return []
    q_emb = embed_query(query)
    results = KNOWLEDGE_COL.query(
        query_embeddings=[q_emb],
        n_results=min(k, KNOWLEDGE_COL.count()),
        include=['documents', 'metadatas', 'distances'],
    )
    return [
        {
            'text': results['documents'][0][i],
            'metadata': results['metadatas'][0][i],
            'distance': results['distances'][0][i],
        }
        for i in range(len(results['documents'][0]))
    ]

def retrieve_styles(query: str = 'professional marketing', top_k: int = None) -> list[dict]:
    k = top_k or CFG.style_top_k
    count = STYLE_COL.count()
    if count == 0:
        return []
    results = STYLE_COL.query(
        query_texts=[query],
        n_results=min(k, count),
        include=['documents', 'metadatas', 'distances'],
    )
    return [
        {
            'document': results['documents'][0][i],
            'metadata': results['metadatas'][0][i],
            'distance': results['distances'][0][i],
        }
        for i in range(len(results['documents'][0]))
    ]

# ── Section 10: Feature Discovery, Feature Library, Campaign Concept ────────
FEATURE_DISCOVERY_PROMPT = """
You are a senior product marketer studying a knowledge base of product
documentation. Identify 5 to 10 distinct, marketable features or
capabilities described in the material below. For each feature, give a
short name and a one-to-two sentence summary of why it matters to
customers. Base every feature strictly on the material provided — do not
invent products, features, or topics that are not present in the text.

KNOWLEDGE BASE:
{knowledge_text}

Return ONLY a JSON array. Each item must have exactly these keys:
{{"name": "...", "summary": "...", "source_files": ["..."]}}
No markdown fences. No explanation.
"""

class FeatureDiscoveryService:
    def __init__(self, knowledge_col: chromadb.Collection, feature_col: chromadb.Collection,
                 cfg: SystemConfig):
        self._knowledge_col = knowledge_col
        self._col = feature_col
        self._cfg = cfg
        self._model = genai.GenerativeModel(cfg.gemini_model)

    def _sample_knowledge(self, limit: int = 40) -> list[dict]:
        if self._knowledge_col.count() == 0:
            return []
        data = self._knowledge_col.get(limit=limit, include=['documents', 'metadatas'])
        return [
            {'text': doc, 'source_file': meta.get('source_file', '')}
            for doc, meta in zip(data['documents'], data['metadatas'])
        ]

    def discover(self, force: bool = False) -> list[dict]:
        if self._col.count() > 0 and not force:
            return []
        chunks = self._sample_knowledge()
        if not chunks:
            return []
        knowledge_text = '\n\n'.join(c['text'] for c in chunks)
        try:
            response = call_with_retry(
                self._model.generate_content,
                FEATURE_DISCOVERY_PROMPT.format(knowledge_text=knowledge_text),
                max_attempts=self._cfg.retry_max_attempts,
                backoff_seconds=self._cfg.retry_backoff_seconds,
                label='generate_content',
            )
        except Exception:
            return []
        raw = response.text.strip()
        raw = re.sub(r'^```[a-z]*\n?', '', raw, flags=re.MULTILINE).strip()
        raw = re.sub(r'\n?```$', '', raw, flags=re.MULTILINE).strip()
        try:
            features = json.loads(raw)
        except Exception:
            return []
        records = []
        for i, f in enumerate(features):
            feature_id = f'feature_{i}_{uuid.uuid4().hex[:8]}'
            name = f.get('name', 'Untitled feature')
            summary = f.get('summary', '')
            source_files = f.get('source_files', [])
            self._col.upsert(
                ids=[feature_id],
                documents=[f'{name}: {summary}'],
                metadatas=[{
                    'feature_id': feature_id,
                    'name': name,
                    'summary': summary,
                    'source_files': json.dumps(source_files),
                }],
            )
            records.append(FeatureRecord(
                feature_id=feature_id, name=name,
                summary=summary, source_files=source_files,
            ))
        return records

CAMPAIGN_CONCEPT_PROMPT = """
You are a senior brand marketing strategist. Below is a list of features
discovered in the product's own documentation, plus supporting knowledge
retrieved from that documentation.

Your job: choose the SINGLE most marketable feature or opportunity from
the list (based only on what is written below — never invent a product,
feature, or topic that is not present), then draft a complete campaign
concept built around it.

DISCOVERED FEATURES:
{feature_list}

SUPPORTING KNOWLEDGE:
{knowledge_context}

Return ONLY a JSON object with exactly these keys:
{{
  "feature_name": "<must exactly match one of the discovered feature names above>",
  "topic": "...",
  "core_message": "...",
  "target_audience": "...",
  "key_differentiators": ["...", "...", "..."],
  "brand_awareness_angle": "..."
}}

RULES:
- feature_name must be copied exactly from the DISCOVERED FEATURES list.
- Base every claim strictly on the supporting knowledge.
- No invented claims. No emojis.
Return ONLY valid JSON. No markdown fences. No explanation.
"""

class CampaignService:
    def __init__(self, feature_col: chromadb.Collection, cfg: SystemConfig):
        self._col = feature_col
        self._cfg = cfg
        self._model = genai.GenerativeModel(cfg.gemini_model)

    def _all_features(self) -> list[dict]:
        count = self._col.count()
        if count == 0:
            return []
        data = self._col.get(limit=count, include=['metadatas'])
        features = []
        for meta in data['metadatas']:
            try:
                source_files = json.loads(meta.get('source_files', '[]'))
            except Exception:
                source_files = []
            features.append({
                'feature_id': meta.get('feature_id', ''),
                'name': meta.get('name', ''),
                'summary': meta.get('summary', ''),
                'source_files': source_files,
            })
        return features

    def generate(self) -> CampaignConcept:
        features = self._all_features()
        if not features:
            features = [{
                'feature_id': '', 'name': 'General product value',
                'summary': 'No discovered features available. Run feature discovery first.',
                'source_files': [],
            }]
        feature_list_text = '\n'.join(f"- {f['name']}: {f['summary']}" for f in features)
        try:
            knowledge_chunks = retrieve_knowledge('key product features and differentiators')
        except Exception:
            knowledge_chunks = []
        knowledge_context = '\n'.join(c['text'] for c in knowledge_chunks) or 'No supporting knowledge retrieved.'
        prompt = CAMPAIGN_CONCEPT_PROMPT.format(
            feature_list=feature_list_text,
            knowledge_context=knowledge_context,
        )
        response = call_with_retry(
            self._model.generate_content, prompt,
            max_attempts=self._cfg.retry_max_attempts,
            backoff_seconds=self._cfg.retry_backoff_seconds,
            label='generate_content',
        )
        raw = response.text.strip()
        raw = re.sub(r'^```[a-z]*\n?', '', raw, flags=re.MULTILINE).strip()
        raw = re.sub(r'\n?```$', '', raw, flags=re.MULTILINE).strip()
        data = json.loads(raw)
        selected_name = data.get('feature_name', features[0]['name'])
        selected = next((f for f in features if f['name'] == selected_name), features[0])
        campaign = CampaignConcept(
            campaign_id=str(uuid.uuid4()),
            topic=data.get('topic', ''),
            core_message=data.get('core_message', ''),
            target_audience=data.get('target_audience', ''),
            key_differentiators=data.get('key_differentiators', []),
            brand_awareness_angle=data.get('brand_awareness_angle', ''),
            feature_name=selected.get('name', ''),
            feature_summary=selected.get('summary', ''),
            source_files=selected.get('source_files', []),
        )
        return campaign

# ── Section 10b: Manual Event Injection ─────────────────────────────────────
EVENT_CAMPAIGN_CONCEPT_PROMPT = """
You are a senior brand marketing strategist. We are launching a new business event/promotion.
Below are the details for the event, along with retrieved supporting product knowledge.

EVENT DETAILS:
Title: {event_title}
Description: {event_description}
Target Audience: {event_audience}

SUPPORTING KNOWLEDGE:
{knowledge_context}

Your job is to draft a complete campaign concept built around this event. Ground the message in the supporting knowledge, linking the event to our core value. 

Return ONLY a JSON object with exactly these keys:
{{
  "topic": "...",
  "core_message": "...",
  "target_audience": "...",
  "key_differentiators": ["...", "...", "..."],
  "brand_awareness_angle": "..."
}}

RULES:
- Base claims strictly on the event details and supporting knowledge.
- No invented claims. No emojis.
Return ONLY valid JSON. No markdown fences. No explanation.
"""

class EventCampaignService:
    def __init__(self, cfg: SystemConfig):
        self._cfg = cfg
        self._model = genai.GenerativeModel(cfg.gemini_model)

    def generate_from_event(self, event: BusinessEvent) -> CampaignConcept:
        try:
            knowledge_chunks = retrieve_knowledge(f'{event.title} {event.description}', top_k=5)
        except Exception:
            knowledge_chunks = []
        knowledge_context = '\n'.join(c['text'] for c in knowledge_chunks) or 'No supporting knowledge retrieved.'
        prompt = EVENT_CAMPAIGN_CONCEPT_PROMPT.format(
            event_title=event.title,
            event_description=event.description,
            event_audience=event.target_audience,
            knowledge_context=knowledge_context,
        )
        response = call_with_retry(
            self._model.generate_content, prompt,
            max_attempts=self._cfg.retry_max_attempts,
            backoff_seconds=self._cfg.retry_backoff_seconds,
            label='generate_content',
        )
        raw = response.text.strip()
        raw = re.sub(r'^```[a-z]*\n?', '', raw, flags=re.MULTILINE).strip()
        raw = re.sub(r'\n?```$', '', raw, flags=re.MULTILINE).strip()
        data = json.loads(raw)
        campaign = CampaignConcept(
            campaign_id=str(uuid.uuid4()),
            topic=data.get('topic', ''),
            core_message=data.get('core_message', ''),
            target_audience=data.get('target_audience', event.target_audience),
            key_differentiators=data.get('key_differentiators', []),
            brand_awareness_angle=data.get('brand_awareness_angle', ''),
            event_id=event.event_id,
            source_files=[c['metadata'].get('source_file') for c in knowledge_chunks if c['metadata'].get('source_file')],
        )
        return campaign

# ── Section 11: Image Prompt Generation ─────────────────────────────────────
class ImagePromptService:
    def __init__(self, cfg: SystemConfig):
        self._cfg = cfg
        self._model = genai.GenerativeModel(cfg.gemini_model)

    def _style_summary(self, style_records: list[dict]) -> str:
        if not style_records:
            return 'Professional corporate style. White or light background. Clean typography.'
        parts = []
        for r in style_records:
            meta = r.get('metadata', {})
            parts.append(
                f'Style reference: {meta.get("visual_style","")}. '
                f'Colours: {meta.get("colour_usage","")}. '
                f'Layout: {meta.get("layout_style","")}.'
            )
        return ' | '.join(parts)

    def generate(self, campaign: CampaignConcept) -> ImagePrompt:
        style_records = retrieve_styles(campaign.topic)
        style_summary = self._style_summary(style_records)
        style_ids = [r['metadata'].get('style_id', '') for r in style_records]
        prompt_instruction = f'''
You are a senior art director creating a text-to-image prompt for a marketing visual.
Generate a single, detailed image generation prompt for this campaign.

CAMPAIGN TOPIC: {campaign.topic}
CORE MESSAGE: {campaign.core_message}
BRAND AWARENESS ANGLE: {campaign.brand_awareness_angle}

HISTORICAL STYLE REFERENCES (derive composition cues from these):
{style_summary}

MANDATORY VISUAL DIRECTIVES:
{VISUAL_GUARD_DIRECTIVES}

Output a single paragraph image prompt (150-200 words). No markdown. No labels. Just the prompt.
'''
        response = call_with_retry(
            self._model.generate_content, prompt_instruction,
            max_attempts=self._cfg.retry_max_attempts,
            backoff_seconds=self._cfg.retry_backoff_seconds,
            label='generate_content',
        )
        prompt_text = response.text.strip()
        img_prompt = ImagePrompt(
            prompt_id=str(uuid.uuid4()),
            campaign_id=campaign.campaign_id,
            prompt_text=prompt_text,
            style_reference_ids=style_ids,
        )
        return img_prompt

    def revise(self, existing_prompt: ImagePrompt, revision_instruction: str) -> ImagePrompt:
        revision_request = f'''
Original image prompt:
{existing_prompt.prompt_text}

Revision instruction from reviewer:
{revision_instruction}

MANDATORY VISUAL DIRECTIVES (preserve these):
{VISUAL_GUARD_DIRECTIVES}

Return a revised single-paragraph image prompt incorporating the revision. No markdown. Just the prompt.
'''
        response = call_with_retry(
            self._model.generate_content, revision_request,
            max_attempts=self._cfg.retry_max_attempts,
            backoff_seconds=self._cfg.retry_backoff_seconds,
            label='generate_content',
        )
        revised_text = response.text.strip()
        history = existing_prompt.revision_history + [existing_prompt.prompt_text]
        revised = ImagePrompt(
            prompt_id=str(uuid.uuid4()),
            campaign_id=existing_prompt.campaign_id,
            prompt_text=revised_text,
            style_reference_ids=existing_prompt.style_reference_ids,
            revision_history=history,
        )
        return revised

# ── Section 12: Image Generation ─────────────────────────────────────────────
class ImageLayoutConfig:
    CANVAS_SIZE = (1080, 1080)
    MARGIN = 64
    LOGO_POSITION = (MARGIN, MARGIN)
    LOGO_MAX_WIDTH = 220
    LOGO_MAX_HEIGHT = 90
    HEADLINE_POSITION = (MARGIN, 320)
    HEADLINE_MAX_WIDTH = 520
    HEADLINE_FONT_SIZE = 54
    HEADLINE_LINE_SPACING = 8
    HEADLINE_COLOR = (18, 22, 34)
    SUBHEADLINE_GAP = 24
    SUBHEADLINE_MAX_WIDTH = 480
    SUBHEADLINE_FONT_SIZE = 27
    SUBHEADLINE_LINE_SPACING = 6
    SUBHEADLINE_COLOR = (70, 78, 94)
    CTA_GAP = 44
    CTA_PADDING = (28, 16)
    CTA_FONT_SIZE = 25
    CTA_BG_COLOR = (23, 97, 255)
    CTA_TEXT_COLOR = (255, 255, 255)
    CTA_CORNER_RADIUS = 10
    FOOTER_MARGIN = 40
    FOOTER_MAX_WIDTH = CANVAS_SIZE[0] - 2 * MARGIN
    FOOTER_FONT_SIZE = 19
    FOOTER_LINE_SPACING = 4
    FOOTER_COLOR = (140, 146, 158)
    FONT_PATH_BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    FONT_PATH_REGULAR = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    DEFAULT_CTA_TEXT = 'Learn More'
    DEFAULT_HEADLINE = 'Trade Smarter'
    DEFAULT_FOOTER = 'Algomojo'

def _load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()

def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont,
                max_width: int) -> list[str]:
    if not text: return []
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        trial = ' '.join(current + [word])
        if draw.textlength(trial, font=font) <= max_width or not current:
            current.append(word)
        else:
            lines.append(' '.join(current))
            current = [word]
    if current:
        lines.append(' '.join(current))
    return lines

def _draw_text_block(draw: ImageDraw.ImageDraw, text: str, position: tuple,
                       font: ImageFont.FreeTypeFont, max_width: int, color: tuple,
                       line_spacing: int = 6, align: str = 'left') -> int:
    if not text: return 0
    lines = _wrap_text(draw, text, font, max_width)
    x, y = position
    bbox = font.getbbox('Ag')
    line_height = bbox[3] - bbox[1]
    cursor_y = y
    for line in lines:
        line_x = x
        if align == 'center':
            line_width = draw.textlength(line, font=font)
            line_x = x + max(0, (max_width - line_width) // 2)
        draw.text((line_x, cursor_y), line, font=font, fill=color)
        cursor_y += line_height + line_spacing
    return cursor_y - y

class ImageGenerationService:
    ROUTER_BASE_URL = 'https://router.huggingface.co/hf-inference/models'
    LOGO_SUBDIR = 'logo'
    LOGO_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp'}

    def __init__(self, cfg: SystemConfig, layout: ImageLayoutConfig = ImageLayoutConfig):
        self._cfg = cfg
        self._layout = layout

    def _background_prompt(self, campaign: Optional[CampaignConcept] = None) -> str:
        theme_hint = f' Visual theme inspired by: {campaign.topic}.' if campaign and campaign.topic else ''
        return (
            'Modern fintech artwork, clean minimalist composition, abstract '
            'financial and trading themed illustration built from candlestick '
            'charts, graphs, and market-data motifs rendered as pure graphic '
            'shapes, soft gradient background, professional corporate colour '
            'palette.' + theme_hint + ' '
            'Large empty negative space occupying the left third of the '
            'image, illustration concentrated on the right side, square '
            '1080x1080 composition. '
            'Absolutely no text, no letters, no numbers, no words, no logos, '
            'no watermarks, no signage of any kind.'
        )

    def _call_hf_router(self, prompt: str, max_attempts: int = 5) -> bytes:
        url = f'{self.ROUTER_BASE_URL}/{self._cfg.flux_model}'
        headers = {'Authorization': f'Bearer {self._cfg.hf_token}'}
        payload = {'inputs': prompt}
        last_error = RuntimeError('No attempts made')
        for attempt in range(1, max_attempts + 1):
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=120)
                if response.status_code == 200:
                    return response.content
                if response.status_code in (429, 503, 504):
                    wait = min(2.0 * (2 ** (attempt - 1)), 30.0)
                    time.sleep(wait)
                    continue
                raise RuntimeError(f'HF router error {response.status_code}: {response.text[:300]}')
            except Exception as e:
                last_error = e
                wait = min(2.0 * (2 ** (attempt - 1)), 30.0)
                time.sleep(wait)
        raise last_error

    @staticmethod
    def _validate_image_bytes(image_bytes: bytes) -> Image.Image:
        try:
            image = Image.open(BytesIO(image_bytes))
            image.load()
            return image
        except Exception as e:
            raise ValueError(f'Invalid image: {e}')

    def generate_background(self, campaign: Optional[CampaignConcept] = None) -> Image.Image:
        prompt = self._background_prompt(campaign)
        image_bytes = self._call_hf_router(prompt)
        image = self._validate_image_bytes(image_bytes)
        if image.size != self._layout.CANVAS_SIZE:
            image = image.resize(self._layout.CANVAS_SIZE, Image.LANCZOS)
        return image.convert('RGB')

    def load_logo(self) -> Optional[Image.Image]:
        logo_dir = self._cfg.root / self.LOGO_SUBDIR
        if not logo_dir.exists(): return None
        candidates = sorted(p for p in logo_dir.glob('*') if p.suffix.lower() in self.LOGO_EXTENSIONS)
        if not candidates: return None
        try:
            logo = Image.open(candidates[0]).convert('RGBA')
            max_w, max_h = self._layout.LOGO_MAX_WIDTH, self._layout.LOGO_MAX_HEIGHT
            scale = min(max_w / logo.width, max_h / logo.height, 1.0)
            new_size = (max(1, int(logo.width * scale)), max(1, int(logo.height * scale)))
            return logo.resize(new_size, Image.LANCZOS)
        except Exception:
            return None

    def draw_headline(self, draw: ImageDraw.ImageDraw, text: str) -> int:
        font = _load_font(self._layout.FONT_PATH_BOLD, self._layout.HEADLINE_FONT_SIZE)
        height = _draw_text_block(draw, text, self._layout.HEADLINE_POSITION, font,
                                  self._layout.HEADLINE_MAX_WIDTH, self._layout.HEADLINE_COLOR,
                                  self._layout.HEADLINE_LINE_SPACING)
        return self._layout.HEADLINE_POSITION[1] + height

    def draw_subheadline(self, draw: ImageDraw.ImageDraw, text: str, start_y: int) -> int:
        font = _load_font(self._layout.FONT_PATH_REGULAR, self._layout.SUBHEADLINE_FONT_SIZE)
        position = (self._layout.MARGIN, start_y + self._layout.SUBHEADLINE_GAP)
        height = _draw_text_block(draw, text, position, font,
                                  self._layout.SUBHEADLINE_MAX_WIDTH, self._layout.SUBHEADLINE_COLOR,
                                  self._layout.SUBHEADLINE_LINE_SPACING)
        return position[1] + height

    def draw_cta_button(self, draw: ImageDraw.ImageDraw, text: str, start_y: int) -> int:
        font = _load_font(self._layout.FONT_PATH_BOLD, self._layout.CTA_FONT_SIZE)
        pad_x, pad_y = self._layout.CTA_PADDING
        bbox = font.getbbox(text)
        text_width = draw.textlength(text, font=font)
        text_height = bbox[3] - bbox[1]
        btn_width = text_width + pad_x * 2
        btn_height = text_height + pad_y * 2
        x = self._layout.MARGIN
        y = start_y + self._layout.CTA_GAP
        draw.rounded_rectangle([x, y, x + btn_width, y + btn_height],
                               radius=self._layout.CTA_CORNER_RADIUS, fill=self._layout.CTA_BG_COLOR)
        draw.text((x + pad_x, y + pad_y - bbox[1]), text, font=font, fill=self._layout.CTA_TEXT_COLOR)
        return y + btn_height

    def draw_footer(self, draw: ImageDraw.ImageDraw, text: str, canvas_height: int) -> None:
        font = _load_font(self._layout.FONT_PATH_REGULAR, self._layout.FOOTER_FONT_SIZE)
        bbox = font.getbbox('Ag')
        line_height = bbox[3] - bbox[1]
        y = canvas_height - self._layout.FOOTER_MARGIN - line_height
        _draw_text_block(draw, text, (self._layout.MARGIN, y), font,
                         self._layout.FOOTER_MAX_WIDTH, self._layout.FOOTER_COLOR,
                         self._layout.FOOTER_LINE_SPACING)

    def compose_marketing_image(self, background: Image.Image, logo: Optional[Image.Image],
                                headline: str, subheadline: str, cta_text: str, footer_text: str) -> Image.Image:
        canvas = background.copy().convert('RGB')
        draw = ImageDraw.Draw(canvas)
        if logo is not None:
            canvas.paste(logo, self._layout.LOGO_POSITION, logo)
        headline_bottom = self.draw_headline(draw, headline)
        subheadline_bottom = self.draw_subheadline(draw, subheadline, headline_bottom)
        self.draw_cta_button(draw, cta_text, subheadline_bottom)
        self.draw_footer(draw, footer_text, canvas.height)
        return canvas

    def generate(self, img_prompt: ImagePrompt, campaign: CampaignConcept,
                 headline: str = None, subheadline: str = None,
                 cta_text: str = None, footer_text: str = None) -> Path:
        headline = headline or campaign.topic or self._layout.DEFAULT_HEADLINE
        subheadline = subheadline or campaign.core_message or campaign.brand_awareness_angle or ''
        cta_text = cta_text or self._layout.DEFAULT_CTA_TEXT
        footer_text = footer_text or campaign.brand_awareness_angle or self._layout.DEFAULT_FOOTER

        background = self.generate_background(campaign)
        logo = self.load_logo()
        composed = self.compose_marketing_image(background, logo, headline, subheadline, cta_text, footer_text)

        filename = f'img_{campaign.campaign_id[:8]}_{img_prompt.prompt_id[:8]}.png'
        out_path = self._cfg.generated_images_dir / filename
        composed.save(out_path, format='PNG')
        return out_path

# ── Section 13: Platform Content Generation ──────────────────────────────────
class PlatformContentService:
    def __init__(self, cfg: SystemConfig):
        self._cfg = cfg
        self._model = genai.GenerativeModel(cfg.gemini_model)

    def _retrieve_supporting_context(self, campaign: CampaignConcept) -> str:
        query = f'{campaign.topic} {campaign.core_message}'
        chunks = retrieve_knowledge(query, top_k=4)
        return '\n'.join(c['text'] for c in chunks)

    def generate(self, campaign: CampaignConcept) -> PlatformContent:
        supporting_ctx = self._retrieve_supporting_context(campaign)
        differentiators = '\n'.join(f'- {d}' for d in campaign.key_differentiators)
        base_prompt = f'''
You are a senior marketing copywriter generating brand awareness content.
CAMPAIGN TOPIC: {campaign.topic}
CORE MESSAGE: {campaign.core_message}
TARGET AUDIENCE: {campaign.target_audience}
BRAND AWARENESS ANGLE: {campaign.brand_awareness_angle}
KEY DIFFERENTIATORS:
{differentiators}

SUPPORTING KNOWLEDGE:
{supporting_ctx}

RULES:
- Base all claims on the provided knowledge only.
- No emojis.
- No invented features or claims.
- Professional tone throughout.
- Generate all platforms in one JSON response.

Return a JSON object with these exact keys:
linkedin, whatsapp, x_twitter, instagram, email_subject, email_body

Return ONLY valid JSON. No markdown fences. No explanation.
'''
        response = call_with_retry(
            self._model.generate_content, base_prompt,
            max_attempts=self._cfg.retry_max_attempts,
            backoff_seconds=self._cfg.retry_backoff_seconds,
            label='generate_content',
        )
        raw = response.text.strip()
        raw = re.sub(r'^```[a-z]*\n?', '', raw, flags=re.MULTILINE).strip()
        raw = re.sub(r'\n?```$', '', raw, flags=re.MULTILINE).strip()
        data = json.loads(raw)
        content = PlatformContent(
            content_id=str(uuid.uuid4()),
            campaign_id=campaign.campaign_id,
            linkedin=data.get('linkedin', ''),
            whatsapp=data.get('whatsapp', ''),
            x_twitter=data.get('x_twitter', ''),
            instagram=data.get('instagram', ''),
            email_subject=data.get('email_subject', ''),
            email_body=data.get('email_body', ''),
        )
        return content

# ── Section 13b: Campaign Package Assembly & Scheduling Suggestions ─────────
SCHEDULING_PROMPT = """
You are a senior social media strategist. Review the generated campaign package below.
Suggest the optimal publishing schedule for these platforms: LinkedIn, WhatsApp, X/Twitter, Instagram, and Email.

CAMPAIGN TOPIC: {campaign_topic}
CORE MESSAGE: {campaign_message}
EVENT DATE (if applicable): {event_date}

Return ONLY a JSON array. Each item must have exactly these keys:
{{"platform": "...", "suggested_date": "YYYY-MM-DD", "suggested_time": "HH:MM", "reasoning": "..."}}
No markdown fences. No explanation.
"""

class CampaignPackageAssemblyService:
    def __init__(self, cfg: SystemConfig):
        self._cfg = cfg
        self._model = genai.GenerativeModel(cfg.gemini_model)

    def generate_suggestions(self, campaign: CampaignConcept, event: Optional[BusinessEvent]) -> list[SchedulingSuggestion]:
        event_date = event.date if event else "Not tied to a specific date (evergreen)"
        prompt = SCHEDULING_PROMPT.format(
            campaign_topic=campaign.topic,
            campaign_message=campaign.core_message,
            event_date=event_date
        )

        try:
            response = call_with_retry(
                self._model.generate_content, prompt,
                max_attempts=self._cfg.retry_max_attempts,
                backoff_seconds=self._cfg.retry_backoff_seconds,
                label='generate_content',
            )
            raw = response.text.strip()
            raw = re.sub(r'^```[a-z]*\n?', '', raw, flags=re.MULTILINE).strip()
            raw = re.sub(r'\n?```$', '', raw, flags=re.MULTILINE).strip()
            data = json.loads(raw)
            suggestions = [
                SchedulingSuggestion(
                    platform=item.get("platform", ""),
                    suggested_date=item.get("suggested_date", ""),
                    suggested_time=item.get("suggested_time", ""),
                    reasoning=item.get("reasoning", "")
                )
                for item in data
            ]
            return suggestions
        except Exception as e:
            return []

    def assemble(
        self,
        campaign: CampaignConcept,
        img_prompt: ImagePrompt,
        content: PlatformContent,
        image_path: Optional[Path],
        event: Optional[BusinessEvent] = None
    ) -> CampaignPackage:
        suggestions = self.generate_suggestions(campaign, event)
        refs = list(set(campaign.source_files))
        package = CampaignPackage(
            package_id=str(uuid.uuid4()),
            campaign_concept=asdict(campaign),
            image_prompt=asdict(img_prompt),
            platform_content=asdict(content),
            image_path=str(image_path) if image_path else "",
            knowledge_references=refs,
            scheduling_suggestions=[asdict(s) for s in suggestions]
        )
        return package

# ── Section 14b: Review & Approval Workflow ──────────────────────────────────
class CampaignApprovalService:
    def __init__(self, cfg: SystemConfig):
        self._cfg = cfg

    def approve_package(self, package: CampaignPackage) -> CampaignPackage:
        package.status = 'approved'
        approved_dir = self._cfg.approved_dir / package.package_id[:8]
        approved_dir.mkdir(parents=True, exist_ok=True)
        img_path = package.image_path
        if img_path and Path(img_path).exists():
            import shutil
            dest = approved_dir / Path(img_path).name
            shutil.copy2(img_path, dest)
            package.image_path = str(dest)
        package_file = approved_dir / 'campaign_package.json'
        with open(package_file, 'w') as f:
            json.dump(asdict(package), f, indent=2)
        return package
