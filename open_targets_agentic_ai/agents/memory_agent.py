# agents/memory_agent.py

import os
import glob
from core.utils import save_json, load_json, timestamp


class MemoryAgent:
    def __init__(self, memory_dir):
        self.memory_dir = memory_dir

    def save_interaction(self, state):
        filename = os.path.join(self.memory_dir, f"memory_{timestamp()}.json")
        payload = {
            "query": state.query,
            "reasoning_trace": state.reasoning_trace,
            "integrated_context": state.integrated_context,
            "final_answer": state.final_answer,
            "validation_report": state.validation_report,
        }
        save_json(filename, payload)

    def retrieve_similar_context(self, query: str, top_k: int = 3):
        """Retrieve past interactions relevant to the current query.

        Scores each saved memory by keyword overlap with the query and
        returns the top-k most relevant memories (score > 0).
        """
        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        scored = []
        for path in glob.glob(os.path.join(self.memory_dir, "memory_*.json")):
            memory = load_json(path)
            if memory is None:
                continue
            score = self._relevance_score(query_tokens, memory)
            if score > 0:
                scored.append((score, memory))

        # Sort descending by score, return top_k
        scored.sort(key=lambda x: x[0], reverse=True)
        return [self._summarize_memory(mem) for _, mem in scored[:top_k]]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _tokenize(text: str):
        """Lowercase split + remove very short tokens."""
        return {tok for tok in text.lower().split() if len(tok) > 2}

    @staticmethod
    def _relevance_score(query_tokens: set, memory: dict) -> float:
        """Compute overlap score between query tokens and a stored memory."""
        # Build a bag of tokens from the stored query, disease name, targets
        mem_text_parts = [memory.get("query", "")]

        ctx = memory.get("integrated_context", {})
        disease = ctx.get("disease")
        if isinstance(disease, dict):
            mem_text_parts.append(disease.get("name", ""))
            mem_text_parts.append(disease.get("id", ""))
        for t in ctx.get("top_targets", []):
            mem_text_parts.append(t.get("symbol", ""))
            mem_text_parts.append(t.get("name", ""))
        for d in ctx.get("known_drugs", []):
            mem_text_parts.append(d.get("drug_name", ""))
            mem_text_parts.append(d.get("target_symbol", ""))

        mem_tokens = set()
        for part in mem_text_parts:
            if part:
                mem_tokens.update(tok for tok in part.lower().split() if len(tok) > 2)

        if not mem_tokens:
            return 0.0

        overlap = query_tokens & mem_tokens
        # Jaccard-like score normalised by query length
        return len(overlap) / len(query_tokens)

    @staticmethod
    def _summarize_memory(memory: dict) -> dict:
        """Return a compact summary of a past interaction for reuse."""
        ctx = memory.get("integrated_context", {})
        disease = ctx.get("disease", {})
        return {
            "previous_query": memory.get("query", ""),
            "disease_name": disease.get("name") if isinstance(disease, dict) else None,
            "top_targets": [
                {"symbol": t.get("symbol"), "score": t.get("score")}
                for t in ctx.get("top_targets", [])[:5]
            ],
            "known_drugs": [
                {"drug_name": d.get("drug_name"), "target": d.get("target_symbol")}
                for d in ctx.get("known_drugs", [])[:5]
            ],
            "reasoning_highlights": memory.get("reasoning_trace", [])[:3],
        }
