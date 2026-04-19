# opentarget/ontology.py

import asyncio
import logging
import os
import time
from typing import Dict, Set, Any, List, Optional

from .client import OTGraphQLClient
from .ot_config import OTClientConfig

logger = logging.getLogger(__name__)

_cfg = OTClientConfig()
_ot = OTGraphQLClient(_cfg)

_CACHE_TTL_S = int(os.getenv("OT_ONTOLOGY_CACHE_TTL_S", "900"))
_CACHE: Dict[str, tuple] = {}
_CACHE_LOCK = asyncio.Lock()


def _cache_key(prefix: str, term: str) -> str:
    return f"{prefix}:{(term or '').strip().lower()}"


async def _cache_get(key: str) -> Optional[Any]:
    if _CACHE_TTL_S <= 0:
        return None
    async with _CACHE_LOCK:
        item = _CACHE.get(key)
        if not item:
            return None
        expires_at, value = item
        if time.monotonic() >= expires_at:
            _CACHE.pop(key, None)
            return None
        return value


async def _cache_set(key: str, value: Any) -> None:
    if _CACHE_TTL_S <= 0:
        return
    async with _CACHE_LOCK:
        _CACHE[key] = (time.monotonic() + _CACHE_TTL_S, value)


# =========================================================
# Disease synonyms + descendants
# =========================================================
async def get_disease_and_descendant_synonyms(disease_name: str) -> Dict[str, Any]:
    """Fetch disease synonyms including all descendant synonyms."""
    cache_key_val = _cache_key("disease_desc_syn", disease_name)
    cached = await _cache_get(cache_key_val)
    if cached is not None:
        return cached

    queries = {
        "search": """
        query Search($q: String!) {
          search(queryString: $q, entityNames: ["disease"], page: { index: 0, size: 1 }) {
            hits { id name }
          }
        }
        """,
        "descendants": """
        query GetDesc($id: String!) {
          disease(efoId: $id) { descendants }
        }
        """,
        "disease_synonyms": """
        query GetDiseaseSynonyms($efoId: String!) {
          disease(efoId: $efoId) {
            name
            synonyms { terms }
          }
        }
        """,
        "metadata": """
        query GetMeta($ids: [String!]!) {
          diseases(efoIds: $ids) {
            name
            synonyms { terms }
          }
        }
        """,
    }

    try:
        search_res = await _ot.run(queries["search"], {"q": disease_name})
        hits = search_res.get("search", {}).get("hits", [])
        if not hits:
            raise ValueError(f"No disease found for {disease_name}")

        root_id = hits[0]["id"]

        disease_res, desc_res = await asyncio.gather(
            _ot.run(queries["disease_synonyms"], {"efoId": root_id}),
            _ot.run(queries["descendants"], {"id": root_id}),
        )

        disease_info = disease_res.get("disease") or {}
        root_synonyms: Set[str] = set()
        if disease_info.get("name"):
            root_synonyms.add(disease_info["name"])
        for group in disease_info.get("synonyms", []) or []:
            root_synonyms.update(group.get("terms", []))

        desc_ids = ((desc_res.get("disease") or {}).get("descendants", [])) or []
        if not desc_ids:
            result = {
                "synonyms": sorted(root_synonyms),
                "descendants": [],
                "combined": sorted(root_synonyms),
            }
            await _cache_set(cache_key_val, result)
            return result

        desc_synonyms: Set[str] = set()
        chunk_size = 500
        sem = asyncio.Semaphore(max(_cfg.metadata_concurrency, 1))

        async def fetch_chunk(chunk: List[str]) -> Dict[str, Any]:
            async with sem:
                return await _ot.run(queries["metadata"], {"ids": chunk})

        tasks = [
            fetch_chunk(desc_ids[i : i + chunk_size])
            for i in range(0, len(desc_ids), chunk_size)
        ]
        for res in await asyncio.gather(*tasks, return_exceptions=True):
            if isinstance(res, Exception):
                logger.warning("metadata fetch failed for %s: %s", disease_name, res)
                continue
            diseases = res.get("diseases", []) or []
            for d in diseases:
                if not d:
                    continue
                if d.get("name"):
                    desc_synonyms.add(d["name"])
                for group in d.get("synonyms", []) or []:
                    desc_synonyms.update(group.get("terms", []))

        combined = sorted(root_synonyms | desc_synonyms)
        result = {
            "synonyms": sorted(root_synonyms),
            "descendants": sorted(desc_synonyms),
            "combined": combined,
        }
        await _cache_set(cache_key_val, result)
        return result
    except Exception as e:
        logger.exception("disease synonyms failed: %s", e)
        raise RuntimeError(f"OpenTargets failed for {disease_name!r}") from e


# =========================================================
# Drug synonyms
# =========================================================
async def get_drug_info(drug_query: str) -> Dict[str, Any]:
    """Fetch drug synonyms and trade names."""
    cache_key_val = _cache_key("drug_info", drug_query)
    cached = await _cache_get(cache_key_val)
    if cached is not None:
        return cached

    search_query = """
    query SearchDrug($q: String!) {
      search(queryString: $q, entityNames: ["drug"], page: {index: 0, size: 1}) {
        hits { id name }
      }
    }
    """
    drug_details_query = """
    query GetDrugDetails($drugId: String!) {
      drug(chemblId: $drugId) {
        id
        name
        synonyms
        tradeNames
        description
      }
    }
    """

    try:
        search_res = await _ot.run(search_query, {"q": drug_query})
        hits = search_res.get("search", {}).get("hits", [])
        if not hits:
            return {"error": f"Drug matching '{drug_query}' not found"}

        drug_id = hits[0]["id"]
        details_res = await _ot.run(drug_details_query, {"drugId": drug_id})
        drug_info = details_res.get("drug", {})

        if not drug_info:
            return {"error": "Drug details could not be retrieved."}

        trade_names = drug_info.get("tradeNames") or []
        synonyms = drug_info.get("synonyms") or []
        combined = sorted(set(trade_names + synonyms))

        result = {
            "name": drug_info.get("name"),
            "id": drug_info.get("id"),
            "trade_names": sorted(set(trade_names)),
            "synonyms": sorted(set(synonyms)),
            "combined": combined,
            "description": drug_info.get("description"),
        }
        await _cache_set(cache_key_val, result)
        return result
    except Exception as e:
        return {"error": str(e)}


# =========================================================
# Target synonyms
# =========================================================
async def get_target_info(target_query: str) -> Dict[str, Any]:
    """Fetch target/gene synonyms, descriptions, and alternative names."""
    cache_key_val = _cache_key("target_info", target_query)
    cached = await _cache_get(cache_key_val)
    if cached is not None:
        return cached

    search_query = """
    query SearchTarget($q: String!) {
      search(queryString: $q, entityNames: ["target"], page: {index: 0, size: 1}) {
        hits { id name }
      }
    }
    """
    target_details_query = """
    query GetTargetDetails($targetId: String!) {
      target(ensemblId: $targetId) {
        id
        approvedSymbol
        approvedName
        biotype
        symbolSynonyms { label }
        nameSynonyms { label }
        functionDescriptions
      }
    }
    """

    try:
        search_res = await _ot.run(search_query, {"q": target_query})
        hits = search_res.get("search", {}).get("hits", [])
        if not hits:
            return {
                "error": f"Target matching '{target_query}' not found",
                "name": None,
                "id": None,
                "approved_name": None,
                "synonyms": [],
                "symbol_synonyms": [],
                "combined": [],
            }

        target_id = hits[0]["id"]
        details_res = await _ot.run(target_details_query, {"targetId": target_id})
        target_info = details_res.get("target", {})

        if not target_info:
            return {
                "error": "Target details could not be retrieved.",
                "name": None,
                "id": target_id,
                "approved_name": None,
                "synonyms": [],
                "symbol_synonyms": [],
                "combined": [],
            }

        approved_symbol = target_info.get("approvedSymbol")
        approved_name = target_info.get("approvedName")
        symbol_synonyms = [
            s.get("label")
            for s in (target_info.get("symbolSynonyms") or [])
            if s.get("label")
        ]
        name_synonyms = [
            s.get("label")
            for s in (target_info.get("nameSynonyms") or [])
            if s.get("label")
        ]

        all_names: Set[str] = set()
        if approved_symbol:
            all_names.add(approved_symbol)
        if approved_name:
            all_names.add(approved_name)
        all_names.update(symbol_synonyms)
        all_names.update(name_synonyms)

        result = {
            "name": approved_symbol,
            "id": target_info.get("id") or target_id,
            "approved_name": approved_name,
            "biotype": target_info.get("biotype"),
            "synonyms": sorted(set(name_synonyms)),
            "symbol_synonyms": sorted(set(symbol_synonyms)),
            "combined": sorted(all_names),
            "description": (target_info.get("functionDescriptions") or [None])[0],
        }
        await _cache_set(cache_key_val, result)
        return result
    except Exception as e:
        return {"error": str(e)}


# =========================================================
# Disease description
# =========================================================
async def get_disease_description(disease_name: str) -> Optional[str]:
    """Get the description text for a disease."""
    search_res = await _ot.run(
        """
        query ($q: String!) {
          search(queryString: $q, entityNames: ["disease"], page: {index: 0, size: 1}) {
            hits { id }
          }
        }
        """,
        {"q": disease_name},
    )
    hits = search_res.get("search", {}).get("hits", [])
    if not hits:
        return None

    disease_id = hits[0]["id"]
    detail = await _ot.run(
        """
        query ($id: String!) {
          disease(efoId: $id) { description }
        }
        """,
        {"id": disease_id},
    )
    return (detail.get("disease") or {}).get("description")
