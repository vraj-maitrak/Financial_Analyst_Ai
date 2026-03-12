"""
RAG Engine — Retrieval-Augmented Generation with ChromaDB
=========================================================
Chunks text from all uploaded documents (PDF, DOCX, CSV summaries, plain text)
into a per-session ChromaDB in-memory collection, then uses semantic search
(via sentence-transformers or a simple TF-IDF fallback) to retrieve the most
relevant passages for any user question.

No persistent disk storage is needed — each session owns its own collection
that is created fresh and destroyed when the session ends.
"""

from __future__ import annotations

import re
import math
import uuid
import hashlib
from typing import List, Dict, Any, Optional, Tuple
from collections import Counter


# ──────────────────────────────────────────────────────────────
#  Tiny pure-Python TF-IDF retriever (zero extra dependencies)
# ──────────────────────────────────────────────────────────────

class _TFIDFRetriever:
    """Lightweight in-memory TF-IDF retriever used when ChromaDB is unavailable."""

    def __init__(self):
        self._docs: List[Dict[str, Any]] = []   # {id, text, metadata}
        self._idf: Dict[str, float] = {}
        self._tf_vecs: List[Dict[str, float]] = []

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        text = text.lower()
        tokens = re.findall(r"[a-z0-9₹$€£%,\.]+", text)
        stopwords = {
            "the","a","an","is","in","on","at","to","of","for","and",
            "or","but","with","this","that","it","as","be","are","was",
            "we","our","their","have","had","has","by","from","its","will",
            "not","can","been","they","than","more","also","which","your",
        }
        return [t for t in tokens if t not in stopwords and len(t) > 1]

    def add_documents(self, texts: List[str], metadatas: List[Dict], ids: List[str]):
        N_before = len(self._docs)
        new_docs = []
        for text, meta, doc_id in zip(texts, metadatas, ids):
            tokens = self._tokenize(text)
            count = Counter(tokens)
            n = max(len(tokens), 1)
            tf = {t: c / n for t, c in count.items()}
            new_docs.append({"id": doc_id, "text": text, "metadata": meta, "tf": tf})
        self._docs.extend(new_docs)

        # Recompute IDF over entire corpus
        N = len(self._docs)
        df: Dict[str, int] = {}
        for doc in self._docs:
            for term in doc["tf"]:
                df[term] = df.get(term, 0) + 1
        self._idf = {t: math.log((N + 1) / (d + 1)) + 1 for t, d in df.items()}

    def query(self, query_text: str, n_results: int = 5) -> Dict[str, Any]:
        q_tokens = self._tokenize(query_text)
        if not q_tokens or not self._docs:
            return {"documents": [[]], "metadatas": [[]], "distances": [[]]}

        q_count = Counter(q_tokens)
        n_q = max(len(q_tokens), 1)
        q_tf = {t: c / n_q for t, c in q_count.items()}

        scores: List[Tuple[float, int]] = []
        for i, doc in enumerate(self._docs):
            score = 0.0
            for term, tf_q in q_tf.items():
                if term in doc["tf"]:
                    score += tf_q * doc["tf"][term] * self._idf.get(term, 1.0)
            scores.append((score, i))

        scores.sort(key=lambda x: -x[0])
        top = scores[:n_results]

        documents = [[self._docs[i]["text"] for _, i in top]]
        metadatas = [[self._docs[i]["metadata"] for _, i in top]]
        distances = [[1.0 - s for s, _ in top]]          # lower = closer
        return {"documents": documents, "metadatas": metadatas, "distances": distances}

    def count(self) -> int:
        return len(self._docs)


# ──────────────────────────────────────────────────────────────
#  ChromaDB wrapper (optional — falls back to TF-IDF)
# ──────────────────────────────────────────────────────────────

def _try_import_chroma():
    try:
        import chromadb
        from chromadb.config import Settings
        return chromadb, Settings
    except ImportError:
        return None, None


class RAGEngine:
    """
    Per-session RAG engine.

    Usage
    -----
    engine = RAGEngine(session_id)
    engine.ingest_parsed_data(parsed_data)          # feed session data
    results = engine.retrieve(query, n_results=5)   # semantic search
    answer  = engine.answer(query, context, llm_fn) # full RAG answer
    """

    CHUNK_SIZE = 400      # characters per chunk
    CHUNK_OVERLAP = 80    # overlap between consecutive chunks

    def __init__(self, session_id: str):
        self.session_id = session_id
        self._collection_name = f"rag_{session_id.replace('-', '_')}"
        self._docs_indexed = 0
        self._use_chroma = False
        self._collection = None
        self._fallback = _TFIDFRetriever()
        self._file_registry: Dict[str, str] = {}   # chunk_id -> source filename

        chromadb, Settings = _try_import_chroma()
        if chromadb:
            try:
                self._chroma_client = chromadb.Client(
                    Settings(anonymized_telemetry=False, is_persistent=False)
                )
                self._collection = self._chroma_client.create_collection(
                    name=self._collection_name,
                    metadata={"hnsw:space": "cosine"},
                )
                self._use_chroma = True
                print(f"  ✅ RAG: ChromaDB collection '{self._collection_name}' created")
            except Exception as e:
                print(f"  ⚠️ RAG: ChromaDB init failed ({e}), using TF-IDF fallback")
        else:
            print("  ℹ️ RAG: chromadb not installed — using TF-IDF fallback")

    # ── Chunking ──────────────────────────────────────────────

    def _chunk_text(self, text: str, source: str, chunk_prefix: str = "") -> List[Dict]:
        """Split text into overlapping chunks, returning list of {id, text, metadata}."""
        if not text or not text.strip():
            return []

        sentences = re.split(r'(?<=[.!?])\s+', text)
        chunks: List[Dict] = []
        buf = chunk_prefix
        for sent in sentences:
            if len(buf) + len(sent) <= self.CHUNK_SIZE:
                buf += " " + sent
            else:
                if buf.strip():
                    cid = hashlib.md5(f"{source}:{buf[:60]}".encode()).hexdigest()[:16]
                    chunks.append({
                        "id": cid,
                        "text": buf.strip(),
                        "metadata": {"source": source, "type": "text"}
                    })
                # Overlap: keep last CHUNK_OVERLAP chars
                buf = buf[-self.CHUNK_OVERLAP:] + " " + sent
        if buf.strip():
            cid = hashlib.md5(f"{source}:{buf[:60]}".encode()).hexdigest()[:16]
            chunks.append({
                "id": cid,
                "text": buf.strip(),
                "metadata": {"source": source, "type": "text"}
            })
        return chunks

    def _df_to_text_chunks(self, df, source: str) -> List[Dict]:
        """Convert a DataFrame into descriptive text chunks for retrieval."""
        import pandas as pd
        chunks = []

        # Column-level descriptions
        numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        cat_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]

        # Summary stats chunk
        summary_lines = [f"Dataset: {source}"]
        summary_lines.append(f"Rows: {len(df)}, Columns: {list(df.columns)}")
        for col in numeric_cols[:12]:
            s = df[col].dropna()
            if len(s):
                summary_lines.append(
                    f"  {col}: total={s.sum():.2f}, mean={s.mean():.2f}, "
                    f"min={s.min():.2f}, max={s.max():.2f}"
                )
        for col in cat_cols[:6]:
            top = df[col].value_counts().head(5)
            summary_lines.append(f"  {col} top values: {', '.join(str(v) for v in top.index)}")

        summary_text = "\n".join(summary_lines)
        cid = hashlib.md5(f"{source}:summary".encode()).hexdigest()[:16]
        chunks.append({
            "id": cid,
            "text": summary_text,
            "metadata": {"source": source, "type": "dataframe_summary"}
        })

        # Aggregated group chunks (category × numeric)
        for cat in cat_cols[:3]:
            for num in numeric_cols[:3]:
                try:
                    grouped = df.groupby(cat)[num].sum().sort_values(ascending=False)
                    lines = [f"{source} — {num} by {cat}:"]
                    for group, val in grouped.head(10).items():
                        lines.append(f"  {group}: {val:,.2f}")
                    text = "\n".join(lines)
                    cid = hashlib.md5(f"{source}:{cat}:{num}".encode()).hexdigest()[:16]
                    chunks.append({
                        "id": cid,
                        "text": text,
                        "metadata": {"source": source, "type": "aggregation",
                                     "group_by": cat, "metric": num}
                    })
                except Exception:
                    pass

        return chunks

    # ── Ingestion ─────────────────────────────────────────────

    def ingest_parsed_data(self, parsed_data: Dict[str, Any]) -> int:
        """
        Ingest all files from a parse session into the RAG store.
        Returns total chunks indexed.
        """
        all_chunks: List[Dict] = []

        for filename, file_info in parsed_data.items():
            ftype = file_info.get("type", "unknown")

            if ftype == "tabular":
                df = file_info.get("data")
                if df is not None and len(df) > 0:
                    all_chunks.extend(self._df_to_text_chunks(df, filename))

            elif ftype == "text":
                raw = file_info.get("data", "")
                if isinstance(raw, str) and raw.strip():
                    all_chunks.extend(self._chunk_text(raw, filename))

                # Also add extracted KPIs as a dedicated chunk
                kpis = file_info.get("extracted_kpis", {})
                if kpis:
                    kpi_lines = [f"Extracted KPIs from {filename}:"]
                    for label, info in kpis.items():
                        kpi_lines.append(f"  {label}: {info.get('formatted', info.get('value', ''))}")
                    cid = hashlib.md5(f"{filename}:kpis".encode()).hexdigest()[:16]
                    all_chunks.append({
                        "id": cid,
                        "text": "\n".join(kpi_lines),
                        "metadata": {"source": filename, "type": "kpis"}
                    })

        if not all_chunks:
            print("  ⚠️ RAG: No chunks to index")
            return 0

        # Deduplicate by ID
        seen_ids = set()
        unique_chunks = []
        for c in all_chunks:
            if c["id"] not in seen_ids:
                seen_ids.add(c["id"])
                unique_chunks.append(c)

        texts = [c["text"] for c in unique_chunks]
        metas = [c["metadata"] for c in unique_chunks]
        ids = [c["id"] for c in unique_chunks]

        if self._use_chroma and self._collection:
            try:
                # ChromaDB can only add ~5000 at a time
                batch = 500
                for i in range(0, len(texts), batch):
                    self._collection.add(
                        documents=texts[i:i+batch],
                        metadatas=metas[i:i+batch],
                        ids=ids[i:i+batch],
                    )
                self._docs_indexed = self._collection.count()
                print(f"  ✅ RAG: ChromaDB indexed {self._docs_indexed} chunks")
            except Exception as e:
                print(f"  ⚠️ RAG: ChromaDB add failed ({e}), switching to TF-IDF")
                self._use_chroma = False
                self._fallback.add_documents(texts, metas, ids)
                self._docs_indexed = self._fallback.count()
        else:
            self._fallback.add_documents(texts, metas, ids)
            self._docs_indexed = self._fallback.count()

        return self._docs_indexed

    # ── Retrieval ─────────────────────────────────────────────

    def retrieve(self, query: str, n_results: int = 5) -> List[Dict[str, Any]]:
        """
        Return list of relevant passages for *query*.

        Each item: {text, source, type, score, chunk_index}
        """
        if self._docs_indexed == 0:
            return []

        n = min(n_results, self._docs_indexed)

        if self._use_chroma and self._collection:
            try:
                raw = self._collection.query(
                    query_texts=[query],
                    n_results=n,
                    include=["documents", "metadatas", "distances"],
                )
                docs = raw.get("documents", [[]])[0]
                metas = raw.get("metadatas", [[]])[0]
                dists = raw.get("distances", [[]])[0]
            except Exception as e:
                print(f"  ⚠️ RAG retrieve error ({e}), using TF-IDF")
                raw = self._fallback.query(query, n)
                docs = raw["documents"][0]
                metas = raw["metadatas"][0]
                dists = raw["distances"][0]
        else:
            raw = self._fallback.query(query, n)
            docs = raw["documents"][0]
            metas = raw["metadatas"][0]
            dists = raw["distances"][0]

        results = []
        for doc, meta, dist in zip(docs, metas, dists):
            relevance = max(0.0, round(1.0 - float(dist), 3))
            results.append({
                "text": doc,
                "source": meta.get("source", "Unknown"),
                "type": meta.get("type", "text"),
                "relevance": relevance,
            })
        return results

    # ── RAG Answer ───────────────────────────────────────────

    def build_rag_context(self, query: str, n_results: int = 5) -> Tuple[str, List[Dict]]:
        """
        Build a numbered context block + source citations for injection into an LLM prompt.
        Returns (context_text, passages_list).
        """
        passages = self.retrieve(query, n_results)
        if not passages:
            return "", []

        lines = ["== RETRIEVED DOCUMENT CONTEXT =="]
        for i, p in enumerate(passages, 1):
            lines.append(f"\n[{i}] Source: {p['source']} (relevance: {p['relevance']:.2f})")
            lines.append(p["text"][:600])  # cap per-chunk length

        return "\n".join(lines), passages

    @property
    def is_ready(self) -> bool:
        return self._docs_indexed > 0

    @property
    def chunk_count(self) -> int:
        return self._docs_indexed


# ──────────────────────────────────────────────────────────────
#  Session-level registry
# ──────────────────────────────────────────────────────────────

_rag_registry: Dict[str, RAGEngine] = {}


def get_or_create_rag(session_id: str) -> RAGEngine:
    if session_id not in _rag_registry:
        _rag_registry[session_id] = RAGEngine(session_id)
    return _rag_registry[session_id]


def delete_rag(session_id: str):
    _rag_registry.pop(session_id, None)
