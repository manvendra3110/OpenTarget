# tools/drug_tool.py

import asyncio
import logging
from typing import Dict, Any

import pandas as pd

from opentarget.drug_data import (
    get_drug_indications,
    get_drug_mechanisms,
    get_drug_master,
    get_drug_profile,
    get_drug_synonyms,
    get_drug_warnings,
    get_drug_pharmacogenomics,
    get_drug_adverse_events,
    get_drug_full,
)
from opentarget.ontology import get_drug_info
from opentarget.resolvers import resolve_drug_id, OpenTargetsNotFound

logger = logging.getLogger(__name__)


class DrugTool:
    """High-level drug tool for the agentic pipeline.

    Wraps drug data retrieval, entity resolution, and synonym enrichment
    into a single interface callable by the researcher agent.
    """

    def search_drug(self, drug_name: str) -> Dict[str, Any]:
        """Resolve a drug name and return its ID + metadata."""
        return asyncio.get_event_loop().run_until_complete(
            self._search_drug_async(drug_name)
        )

    async def _search_drug_async(self, drug_name: str) -> Dict[str, Any]:
        try:
            drug_id, resolved_name = await resolve_drug_id(drug_name)
            return {"id": drug_id, "name": resolved_name, "status": "found"}
        except OpenTargetsNotFound:
            return {"id": None, "name": drug_name, "status": "not_found"}

    def get_indications(self, drug_name: str) -> pd.DataFrame:
        """Get all disease indications for a drug."""
        return asyncio.get_event_loop().run_until_complete(
            get_drug_indications(drug_name)
        )

    def get_mechanisms(self, drug_name: str) -> pd.DataFrame:
        """Get mechanisms of action for a drug."""
        return asyncio.get_event_loop().run_until_complete(
            get_drug_mechanisms(drug_name)
        )

    def get_master(self, drug_name: str) -> pd.DataFrame:
        """Get indications + mechanisms merged for a drug."""
        return asyncio.get_event_loop().run_until_complete(get_drug_master(drug_name))

    def get_synonyms(self, drug_name: str) -> Dict[str, Any]:
        """Get drug synonyms and trade names."""
        return asyncio.get_event_loop().run_until_complete(get_drug_info(drug_name))

    def get_drug_synonyms(self, drug_name: str) -> pd.DataFrame:
        """Get drug synonyms and trade names as a DataFrame."""
        return asyncio.get_event_loop().run_until_complete(get_drug_synonyms(drug_name))

    def get_profile(self, drug_name: str) -> pd.DataFrame:
        """Get basic drug profile: identity, adverse event summary, cross-refs."""
        return asyncio.get_event_loop().run_until_complete(get_drug_profile(drug_name))

    def get_warnings(self, drug_name: str) -> pd.DataFrame:
        """Get drug safety warnings (black-box, withdrawn, etc.)."""
        return asyncio.get_event_loop().run_until_complete(get_drug_warnings(drug_name))

    def get_pharmacogenomics(self, drug_name: str) -> pd.DataFrame:
        """Get pharmacogenomics data: genotype → phenotype relationships."""
        return asyncio.get_event_loop().run_until_complete(
            get_drug_pharmacogenomics(drug_name)
        )

    def get_adverse_events(self, drug_name: str) -> pd.DataFrame:
        """Get detailed adverse event rows (name, count, logLR, meddraCode)."""
        return asyncio.get_event_loop().run_until_complete(
            get_drug_adverse_events(drug_name)
        )

    def get_full(self, drug_name: str) -> Dict[str, pd.DataFrame]:
        """Get all drug data concurrently as a dict of DataFrames."""
        return asyncio.get_event_loop().run_until_complete(get_drug_full(drug_name))

    def gather_evidence(self, drug_name: str) -> Dict[str, Any]:
        """
        Full evidence-gathering pipeline for a drug query.
        Returns a structured dict with indications, mechanisms, synonyms.
        """
        return asyncio.get_event_loop().run_until_complete(
            self._gather_evidence_async(drug_name)
        )

    async def _gather_evidence_async(self, drug_name: str) -> Dict[str, Any]:
        try:
            drug_id, resolved_name = await resolve_drug_id(drug_name)
        except OpenTargetsNotFound:
            return {
                "status": "not_found",
                "drug_name": drug_name,
                "master_df": pd.DataFrame(),
                "profile_df": pd.DataFrame(),
                "synonyms_df": pd.DataFrame(),
                "warnings_df": pd.DataFrame(),
                "pharmacogenomics_df": pd.DataFrame(),
                "adverse_events_df": pd.DataFrame(),
                "synonyms": [],
                "description": "",
            }

        full_data, drug_info, synonyms_df = await asyncio.gather(
            get_drug_full(drug_name),
            get_drug_info(drug_name),
            get_drug_synonyms(drug_name),
        )

        # Build the master merged view (indications + mechanisms)
        df_master = await get_drug_master(drug_name)

        return {
            "status": "success",
            "drug_id": drug_id,
            "drug_name": resolved_name,
            "master_df": df_master,
            "profile_df": full_data.get("profile", pd.DataFrame()),
            "synonyms_df": synonyms_df,
            "warnings_df": full_data.get("warnings", pd.DataFrame()),
            "pharmacogenomics_df": full_data.get("pharmacogenomics", pd.DataFrame()),
            "adverse_events_df": full_data.get("adverse_events", pd.DataFrame()),
            "synonyms": drug_info.get("combined", []),
            "description": drug_info.get("description", ""),
            "row_count": len(df_master),
        }
