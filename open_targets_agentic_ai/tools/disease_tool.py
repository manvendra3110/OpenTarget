# tools/disease_tool.py

import asyncio
import logging
from typing import Dict, Any, List

import pandas as pd

from opentarget.disease_data import (
    get_disease_drugs,
    get_disease_targets,
    get_disease_combined_knowledge,
    get_disease_phenotypes,
    get_disease_gwas,
    get_disease_full,
    get_disease_synonyms,
)
from opentarget.ontology import (
    get_disease_and_descendant_synonyms,
    get_disease_description,
)
from opentarget.resolvers import resolve_disease_id, OpenTargetsNotFound

logger = logging.getLogger(__name__)


class DiseaseTool:
    """High-level disease tool for the agentic pipeline.

    Wraps disease data retrieval, entity resolution, and ontology enrichment
    into a single interface callable by the researcher agent.
    """

    def search_disease(self, disease_name: str) -> Dict[str, Any]:
        """Resolve a disease name and return its ID + metadata."""
        return asyncio.get_event_loop().run_until_complete(
            self._search_disease_async(disease_name)
        )

    async def _search_disease_async(self, disease_name: str) -> Dict[str, Any]:
        try:
            disease_id, resolved_name = await resolve_disease_id(disease_name)
            return {
                "id": disease_id,
                "name": resolved_name,
                "status": "found",
            }
        except OpenTargetsNotFound:
            return {"id": None, "name": disease_name, "status": "not_found"}

    def get_drugs(self, disease_name: str) -> pd.DataFrame:
        """Get all drugs associated with a disease."""
        return asyncio.get_event_loop().run_until_complete(
            get_disease_drugs(disease_name)
        )

    def get_targets(self, disease_name: str) -> pd.DataFrame:
        """Get all target associations for a disease."""
        return asyncio.get_event_loop().run_until_complete(
            get_disease_targets(disease_name)
        )

    def get_combined_knowledge(self, disease_name: str) -> pd.DataFrame:
        """Get drugs + target scores merged for a disease."""
        return asyncio.get_event_loop().run_until_complete(
            get_disease_combined_knowledge(disease_name)
        )

    def get_phenotypes(self, disease_name: str) -> pd.DataFrame:
        """Get HPO phenotypes / clinical signs & symptoms for a disease."""
        return asyncio.get_event_loop().run_until_complete(
            get_disease_phenotypes(disease_name)
        )

    def get_gwas(self, disease_name: str) -> pd.DataFrame:
        """Get GWAS evidence for all targets associated with a disease."""
        return asyncio.get_event_loop().run_until_complete(
            get_disease_gwas(disease_name)
        )

    def get_full(self, disease_name: str) -> Dict[str, pd.DataFrame]:
        """Get all disease data: drugs, phenotypes, targets, gwas, legacy."""
        return asyncio.get_event_loop().run_until_complete(
            get_disease_full(disease_name)
        )

    def get_disease_synonyms(self, disease_name: str) -> pd.DataFrame:
        """Get synonyms and obsolete terms from Open Targets Platform."""
        return asyncio.get_event_loop().run_until_complete(
            get_disease_synonyms(disease_name)
        )

    def get_synonyms(self, disease_name: str) -> Dict[str, Any]:
        """Get disease synonyms including descendant synonyms (ontology)."""
        return asyncio.get_event_loop().run_until_complete(
            get_disease_and_descendant_synonyms(disease_name)
        )

    def get_description(self, disease_name: str) -> str:
        """Get description text for a disease."""
        return (
            asyncio.get_event_loop().run_until_complete(
                get_disease_description(disease_name)
            )
            or ""
        )

    def gather_evidence(self, disease_name: str) -> Dict[str, Any]:
        """
        Full evidence-gathering pipeline for a disease query.
        Returns a structured dict with drugs, targets, synonyms, description.
        """
        return asyncio.get_event_loop().run_until_complete(
            self._gather_evidence_async(disease_name)
        )

    async def _gather_evidence_async(self, disease_name: str) -> Dict[str, Any]:
        try:
            disease_id, resolved_name = await resolve_disease_id(disease_name)
        except OpenTargetsNotFound:
            return {
                "status": "not_found",
                "disease_name": disease_name,
                "drugs": pd.DataFrame(),
                "targets": pd.DataFrame(),
                "phenotypes": pd.DataFrame(),
                "gwas": pd.DataFrame(),
                "synonyms": [],
                "description": "",
            }

        df_combined, synonyms_data, description, df_phenotypes, df_gwas = (
            await asyncio.gather(
                get_disease_combined_knowledge(disease_name),
                get_disease_and_descendant_synonyms(disease_name),
                get_disease_description(disease_name),
                get_disease_phenotypes(disease_name),
                get_disease_gwas(disease_name),
            )
        )

        return {
            "status": "success",
            "disease_id": disease_id,
            "disease_name": resolved_name,
            "combined_df": df_combined,
            "phenotypes_df": df_phenotypes,
            "gwas_df": df_gwas,
            "synonyms": synonyms_data.get("combined", []),
            "description": description or "",
            "row_count": len(df_combined),
        }
