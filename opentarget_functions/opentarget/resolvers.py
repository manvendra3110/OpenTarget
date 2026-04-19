# opentarget/resolvers.py

import logging
from typing import Tuple, Optional

from .client import OTGraphQLClient
from .ot_config import OTClientConfig

logger = logging.getLogger(__name__)

_cfg = OTClientConfig()
_ot = OTGraphQLClient(_cfg)


class OpenTargetsNotFound(RuntimeError):
    """Entity could not be resolved in Open Targets."""


async def resolve_disease_id(disease_name_or_id: str) -> Tuple[str, str]:
    """Resolve a disease name or EFO/MONDO ID to (disease_id, disease_name)."""
    t = (disease_name_or_id or "").strip()
    if not t:
        raise ValueError("disease_name_or_id is empty")

    if t.upper().startswith(("EFO_", "MONDO_")):
        did = t.upper()
        q = "query($id:String!){disease(efoId:$id){id name}}"
        d = (await _ot.run(q, {"id": did})).get("disease") or {}
        if not d:
            hit = await _ot.search_first_hit(t, "disease")
            if not hit:
                return did, None
            return hit["id"], hit.get("name")
        return d.get("id") or did, d.get("name")

    hit = await _ot.search_first_hit(t, "disease")
    if not hit:
        raise OpenTargetsNotFound(f"Disease not found: {t}")
    return hit["id"], hit.get("name")


async def resolve_drug_id(drug_name_or_id: str) -> Tuple[str, str]:
    """Resolve a drug name or ChEMBL ID to (drug_id, drug_name)."""
    t = (drug_name_or_id or "").strip()
    if not t:
        raise ValueError("drug_name_or_id is empty")

    if t.upper().startswith("CHEMBL"):
        chembl = t.upper()
        q = "query($id:String!){drug(chemblId:$id){id name}}"
        d = (await _ot.run(q, {"id": chembl})).get("drug") or {}
        if not d:
            raise OpenTargetsNotFound(f"Drug not found: {t}")
        return d.get("id") or chembl, d.get("name")

    hit = await _ot.search_first_hit(t, "drug")
    if not hit:
        raise OpenTargetsNotFound(f"Drug not found: {t}")
    return hit["id"], hit.get("name")


async def resolve_target_id(target_symbol_or_id: str) -> Tuple[str, str]:
    """Resolve a gene symbol or Ensembl ID to (target_id, target_name)."""
    t = (target_symbol_or_id or "").strip()
    if not t:
        raise ValueError("target_symbol_or_id is empty")

    if t.upper().startswith("ENS"):
        tid = t
        q = "query($id:String!){target(ensemblId:$id){id approvedSymbol approvedName}}"
        d = (await _ot.run(q, {"id": tid})).get("target") or {}
        if not d:
            return tid, None
        return d.get("id") or tid, d.get("approvedSymbol") or d.get("approvedName")

    hit = await _ot.search_first_hit(t, "target")
    if not hit:
        raise OpenTargetsNotFound(f"Target not found: {t}")
    return hit["id"], hit.get("name")


async def resolve_entity(term: str) -> Optional[dict]:
    """
    Resolve a biomedical term using Open Targets mapIds.
    Returns dict with keys: surface_form, type, id, resolution_method.
    """
    t = (term or "").strip()
    if not t:
        return {
            "surface_form": None,
            "type": None,
            "id": None,
            "resolution_method": "not_found",
        }

    try:
        data = await _ot.run(
            """
            query ($terms:[String!]!) {
              mapIds(queryTerms:$terms) {
                mappings {
                  hits { id entity }
                }
              }
            }
            """,
            {"terms": [t]},
        )

        hits = []
        for m in (data.get("mapIds") or {}).get("mappings", []):
            hits.extend(m.get("hits") or [])

        if not hits:
            return {
                "surface_form": t,
                "type": None,
                "id": None,
                "resolution_method": "not_found",
            }

        best = hits[0]
        return {
            "surface_form": t,
            "type": str(best["entity"]).lower(),
            "id": str(best["id"]),
            "resolution_method": "mapIds",
        }
    except Exception:
        logger.exception("mapIds resolution failed for %s", t)
        return {
            "surface_form": t,
            "type": None,
            "id": None,
            "resolution_method": "not_found",
        }
