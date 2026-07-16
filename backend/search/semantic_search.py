import logging
import os
import re
from typing import Any

import requests

from backend.crawler.crawler import crawl_url
from backend.database.vector_store import VectorStore
from backend.embeddings.embedder import Embedder

logger = logging.getLogger("neurosearch")


class SearchService:
    def __init__(self):
        self.embedder = None
        self.vector_store = None

    def _get_embedder(self) -> Embedder:
        if self.embedder is None:
            self.embedder = Embedder()
        return self.embedder

    def _get_vector_store(self) -> VectorStore:
        if self.vector_store is None:
            self.vector_store = VectorStore()
        return self.vector_store

    def _clean_text(self, text: str) -> str:
        text = re.sub(r"\s+", " ", text).strip()
        return text

    _NAV_JUNK_RE = re.compile(
        r"(?i)^(navigation|footer|header|table of contents|references|citations|"
        r"cookie policy|privacy policy|terms of use|accessibility|menu|menu items|"
        r"subscribe|sign in|log in|download|about us|contact us|customer support)\W*$"
    )

    def _clean_chunk(self, chunk: str) -> str:
        # Only normalize whitespace here — never delete words out of real sentences.
        return self._clean_text(chunk)

    def _is_nav_junk(self, chunk: str) -> bool:
        # Drop chunks that ARE a nav/footer label, not chunks that merely contain
        # a common word like "about" or "support" inside a real sentence.
        return bool(self._NAV_JUNK_RE.match(chunk.strip())) or len(chunk.split()) < 8

    def _chunk_text(self, text: str) -> list[str]:
        text = self._clean_text(text)
        if not text:
            return []
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        chunks = []
        for paragraph in paragraphs:
            chunk = self._clean_chunk(paragraph)
            if chunk and not self._is_nav_junk(chunk):
                chunks.append(chunk)
        return chunks

    def crawl_and_index(self, url: str) -> dict[str, Any]:
        logger.info("Starting crawl for %s", url)
        result = crawl_url(url)
        markdown = result.get("markdown", "")
        chunks = self._chunk_text(markdown)
        # Log chunk count and sample of extracted content for debugging extraction issues.
        sample = (markdown or "")[:200].replace("\n", " ")
        logger.info("Extracted %s chunks from %s; sample: %s", len(chunks), url, sample)
        embedder = self._get_embedder()
        vector_store = self._get_vector_store()
        documents = []
        for idx, chunk in enumerate(chunks):
            try:
                embedding = embedder.embed_text(chunk)
            except Exception as exc:
                logger.exception("Embedding generation failed for chunk %s", idx)
                raise RuntimeError("AI server is unavailable.") from exc
            documents.append(
                {
                    "id": f"{url}:{idx}",
                    "text": chunk,
                    "embedding": embedding,
                    "metadata": {"source": url, "title": result.get("title", url)},
                }
            )
        if documents:
            vector_store.clear()  # remove any previously crawled site's data before indexing this one
            vector_store.add_documents(documents)
        else:
            logger.warning("No non-empty chunks extracted for %s; skipping vector index update", url)
        logger.info("Indexed %s chunks for %s; sample: %s", len(chunks), url, sample)
        summary = chunks[0][:300] if chunks else "No content extracted"
        return {"source": url, "chunks": len(chunks), "summary": summary}

    def _rerank_chunks(self, query: str, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        query_terms = set(re.findall(r"[a-z0-9]+", query.lower()))
        ranked = []
        for item in items:
            content = (item.get("content") or "").lower()
            overlap = sum(1 for term in query_terms if term in content)
            score = item.get("score", 0.0) + min(overlap * 0.08, 0.4)
            ranked.append({**item, "rerank_score": round(score, 3)})
        ranked.sort(key=lambda item: item["rerank_score"], reverse=True)
        return ranked[:5]

    def _build_context(self, items: list[dict[str, Any]]) -> list[str]:
        unique_chunks = []
        seen = set()
        for item in items:
            chunk = self._clean_chunk(item.get("content", ""))
            if not chunk or self._is_nav_junk(chunk):
                continue
            normalized = re.sub(r"\s+", " ", chunk).lower()
            if normalized in seen:
                continue
            seen.add(normalized)
            unique_chunks.append(chunk)
        return unique_chunks[:4]

    def _generate_with_llm(self, question: str, context: str) -> str | None:
        api_key = os.getenv("OPENAI_API_KEY") or os.getenv("GEMINI_API_KEY")
        if not api_key:
            return None

        bullet_instruction = "Format the answer as bullet points using '-' at the start of each bullet."
        try:
            if os.getenv("OPENAI_API_KEY"):
                response = requests.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [
                            {"role": "system", "content": f"You are NeuroSearch. Answer only from the provided context. If the context does not contain the answer, say exactly: I couldn't find this information on the crawled website. {bullet_instruction}"},
                            {"role": "user", "content": f"Question:\n{question}\n\nContext:\n{context}"},
                        ],
                        "temperature": 0.2,
                    },
                    timeout=30,
                )
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            logger.warning("OpenAI generation failed: %s", exc)

        try:
            if os.getenv("GEMINI_API_KEY"):
                response = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key}",
                    json={"contents": [{"parts": [{"text": f"You are NeuroSearch. Answer only from the provided context. If the context does not contain the answer, say exactly: I couldn't find this information on the crawled website. {bullet_instruction}\n\nQuestion:\n{question}\n\nContext:\n{context}"}]}]},
                    timeout=30,
                )
                response.raise_for_status()
                data = response.json()
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception as exc:
            logger.warning("Gemini generation failed: %s", exc)

        return None

    def _generate_fallback_answer(self, question: str, context: list[str]) -> str:
        if not context:
            return "I couldn't find this information on the crawled website."

        summary = " ".join(context[:3])
        summary = re.sub(r"\s+", " ", summary).strip()
        words = summary.split()
        if len(words) > 90:
            summary = " ".join(words[:90]) + "..."

        return "- " + f"{summary}".replace("\n", "\n- ") + "\n- The most relevant details are summarized from the crawled content.\n- The response focuses on the question asked rather than raw document text."

    def _generate_answer(self, question: str, context: list[str]) -> str:
        context_text = "\n\n".join(context)
        if not context_text.strip():
            return "I couldn't find this information on the crawled website."

        llm_answer = self._generate_with_llm(question, context_text)
        if llm_answer:
            llm_answer = llm_answer.strip()
            if not llm_answer.startswith("- "):
                llm_answer = "- " + llm_answer
            words = llm_answer.split()
            if len(words) > 220:
                llm_answer = " ".join(words[:220]) + "..."
            return llm_answer

        return self._generate_fallback_answer(question, context)

    def search(self, query: str) -> dict[str, Any]:
        logger.info("Searching for query: %s", query)
        embedder = self._get_embedder()
        vector_store = self._get_vector_store()
        try:
            query_embedding = embedder.embed_text(query)
        except Exception as exc:
            logger.exception("Embedding generation failed for search query")
            raise RuntimeError("AI server is unavailable.") from exc
        results = vector_store.search(query_embedding, top_k=8)
        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]
        items = []
        for doc, meta, distance in zip(documents, metadatas, distances):
            items.append({"content": doc, "source": meta.get("source", "unknown"), "title": meta.get("title", "unknown"), "score": round(float(1 - distance), 3)})

        ranked_items = self._rerank_chunks(query, items)
        context_chunks = self._build_context(ranked_items)
        answer = self._generate_answer(query, context_chunks)
        logger.info("Search produced answer from %s context chunks", len(context_chunks))
        return {
            "answer": answer,
            "sources": [
                {"source": item.get("source", "unknown"), "title": item.get("title", "unknown")}
                for item in ranked_items[:3]
                if item.get("source")
            ],
            "query": query,
            "results": [],
        }
