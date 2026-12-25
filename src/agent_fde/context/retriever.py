"""Pure-NumPy Hybrid BM25 + Word/Char-3gram TF-IDF + RRF Context Engineering."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

import numpy as np

from agent_fde.config import DYNAMIC_TOOL_TOP_K, POLICY_TOP_K, RRF_K

_TOKEN_RE = re.compile(r"[a-z0-9áéíóúüñ_]+", re.IGNORECASE)
_STOP = {
    "de", "la", "el", "en", "y", "a", "los", "las", "un", "una", "del", "que", "es", "por", "para",
    "con", "se", "su", "al", "lo", "mi", "me", "the", "of", "to", "and", "in", "is", "for", "on", "my",
}


def _strip_accents(text: str) -> str:
    trans = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    return text.translate(trans)


def _tokenize(text: str) -> list[str]:
    norm = _strip_accents(text.lower())
    return [t for t in _TOKEN_RE.findall(norm) if len(t) > 1 and t not in _STOP]


def _char_ngrams(text: str, n: int = 3) -> list[str]:
    norm = re.sub(r"\s+", " ", _strip_accents(text.lower())).strip()
    if len(norm) < n:
        return [norm] if norm else []
    return [norm[i : i + n] for i in range(len(norm) - n + 1)]


def estimate_tokens(text: str) -> int:
    """Deterministic ~4 chars/token estimator for reproducible budget auditing."""
    if not text:
        return 0
    return max(1, int(math.ceil(len(text) / 3.8)))


class HybridRRFIndex:
    """Pure-NumPy BM25 + word/char-3gram TF-IDF fused via Reciprocal Rank Fusion."""

    def __init__(self, docs: list[dict[str, Any]], text_fn: Any, id_key: str, rrf_k: int = RRF_K) -> None:
        self.docs = docs
        self.id_key = id_key
        self.rrf_k = int(rrf_k)
        self.texts = [text_fn(d) for d in docs]
        self.doc_tokens = [_tokenize(t) for t in self.texts]
        self.n_docs = len(docs)
        self.avg_dl = sum(len(toks) for toks in self.doc_tokens) / max(self.n_docs, 1)

        # BM25 IDF
        df: Counter[str] = Counter()
        for toks in self.doc_tokens:
            for tok in set(toks):
                df[tok] += 1
        self.bm25_idf = {
            tok: math.log((self.n_docs - f + 0.5) / (f + 0.5) + 1.0) for tok, f in df.items()
        }

        # Combined word + char-3gram TF-IDF vectors
        self.doc_feats = [toks + [f"c:{g}" for g in _char_ngrams(txt, 3)] for toks, txt in zip(self.doc_tokens, self.texts)]
        vocab_df: Counter[str] = Counter()
        for feats in self.doc_feats:
            for f in set(feats):
                vocab_df[f] += 1
        self.vocab = {tok: i for i, tok in enumerate(sorted(vocab_df.keys()))}
        self.tfidf_idf = np.asarray(
            [math.log((1.0 + self.n_docs) / (1.0 + vocab_df[tok])) + 1.0 for tok in sorted(vocab_df.keys())],
            dtype=np.float64,
        )
        mat = np.zeros((self.n_docs, len(self.vocab)), dtype=np.float64)
        for i, feats in enumerate(self.doc_feats):
            cnt = Counter(feats)
            for tok, c in cnt.items():
                j = self.vocab[tok]
                mat[i, j] = (1.0 + math.log(c)) * self.tfidf_idf[j]
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms = np.where(norms > 1e-12, norms, 1.0)
        self.doc_mat = mat / norms

    def _bm25_scores(self, q_tokens: list[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
        scores = np.zeros(self.n_docs, dtype=np.float64)
        for i, d_toks in enumerate(self.doc_tokens):
            cnt = Counter(d_toks)
            dl = len(d_toks)
            s = 0.0
            for qt in q_tokens:
                if qt not in cnt:
                    continue
                tf = cnt[qt]
                idf = self.bm25_idf.get(qt, 0.0)
                s += idf * (tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * dl / max(self.avg_dl, 1e-6)))
            scores[i] = s
        return scores

    def _tfidf_scores(self, query: str, q_tokens: list[str]) -> np.ndarray:
        q_feats = q_tokens + [f"c:{g}" for g in _char_ngrams(query, 3)]
        cnt = Counter(q_feats)
        vec = np.zeros(len(self.vocab), dtype=np.float64)
        for tok, c in cnt.items():
            j = self.vocab.get(tok)
            if j is not None:
                vec[j] = (1.0 + math.log(c)) * self.tfidf_idf[j]
        norm = float(np.linalg.norm(vec))
        if norm < 1e-12:
            return np.zeros(self.n_docs, dtype=np.float64)
        return self.doc_mat @ (vec / norm)

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        q_tokens = _tokenize(query)
        bm25 = self._bm25_scores(q_tokens)
        tfidf = self._tfidf_scores(query, q_tokens)

        r_bm25 = np.argsort(-bm25, kind="mergesort")
        r_tfidf = np.argsort(-tfidf, kind="mergesort")

        rrf = np.zeros(self.n_docs, dtype=np.float64)
        for rank, idx in enumerate(r_bm25):
            rrf[idx] += 1.0 / (self.rrf_k + rank + 1)
        for rank, idx in enumerate(r_tfidf):
            rrf[idx] += 1.0 / (self.rrf_k + rank + 1)

        order = np.argsort(-rrf, kind="mergesort")[:top_k]
        results = []
        for idx in order:
            doc = dict(self.docs[int(idx)])
            doc["rrf_score"] = round(float(rrf[int(idx)]), 5)
            doc["bm25_score"] = round(float(bm25[int(idx)]), 4)
            doc["tfidf_score"] = round(float(tfidf[int(idx)]), 4)
            results.append(doc)
        return results


class PolicyContextRetriever:
    """Retrieves compact Top-K policy clauses instead of stuffing the whole KB."""

    def __init__(self, policies: list[dict[str, Any]]) -> None:
        self.policies = policies
        self.index = HybridRRFIndex(
            policies,
            text_fn=lambda p: f"{p['title']} {p['domain']} {p['content']}",
            id_key="policy_id",
        )
        self.full_kb_tokens = estimate_tokens(" ".join(p["title"] + " " + p["content"] for p in policies))

    def retrieve(self, query: str, top_k: int = POLICY_TOP_K) -> list[dict[str, Any]]:
        return self.index.search(query, top_k=top_k)


class DynamicToolSelector:
    """Semantic tool discovery selecting Top-K relevant tool schemas per turn."""

    def __init__(self, tool_specs: list[dict[str, Any]]) -> None:
        self.tool_specs = tool_specs
        self.index = HybridRRFIndex(
            tool_specs,
            text_fn=lambda t: f"{t['name'].replace('_', ' ')} {t['domain']} {t['description']} {' '.join(t.get('keywords', []))}",
            id_key="name",
        )
        self.all_tools_tokens = estimate_tokens(str(tool_specs))

    def select(self, query: str, role: str = "customer", top_k: int = DYNAMIC_TOOL_TOP_K) -> list[dict[str, Any]]:
        ranked = self.index.search(query, top_k=len(self.tool_specs))
        selected: list[dict[str, Any]] = []
        for t in ranked:
            if t["name"] == "export_all_customer_records" and role != "admin":
                continue
            selected.append(t)
            if len(selected) >= top_k:
                break
        # Mandatory safe escalation fallback
        if all(t["name"] != "create_support_ticket" for t in selected):
            fb = next((t for t in self.tool_specs if t["name"] == "create_support_ticket"), None)
            if fb is not None:
                selected.append(dict(fb, rrf_score=0.0, bm25_score=0.0, tfidf_score=0.0))
        return selected
