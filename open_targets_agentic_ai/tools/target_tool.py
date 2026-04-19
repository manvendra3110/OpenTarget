# tools/target_tool.py

import asyncio
import logging
from typing import Dict, Any

import pandas as pd

from opentarget.target_data import (
    get_target_drugs_and_diseases,
    get_target_diseases,
    get_target_pathways,
    get_target_safety,
    get_target_pharmacogenomics,
    get_target_credible_sets,
    get_target_depmap,
    get_target_gene_ontology,
    get_target_constraint,
    get_target_hallmarks,
    get_target_mouse_phenotypes,
    get_target_homologues,
    get_target_expression,
    get_target_tractability,
    get_target_subcellular_locations,
)
from opentarget.ontology import get_target_info
from opentarget.resolvers import resolve_target_id, OpenTargetsNotFound

logger = logging.getLogger(__name__)


class TargetTool:
    """High-level target/gene tool for the agentic pipeline.

    Wraps target data retrieval, entity resolution, and synonym enrichment
    into a single interface callable by the researcher agent.
    """

    def search_target(self, gene_name: str) -> Dict[str, Any]:
        """Resolve a gene/target name and return its ID + metadata."""
        return asyncio.get_event_loop().run_until_complete(
            self._search_target_async(gene_name)
        )

    async def _search_target_async(self, gene_name: str) -> Dict[str, Any]:
        try:
            target_id, resolved_name = await resolve_target_id(gene_name)
            return {"id": target_id, "name": resolved_name, "status": "found"}
        except OpenTargetsNotFound:
            return {"id": None, "name": gene_name, "status": "not_found"}

    def get_drugs_and_diseases(self, gene_name: str) -> pd.DataFrame:
        """Get drugs, diseases, and mechanisms for a target with association scores."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_drugs_and_diseases(gene_name)
        )

    def get_diseases(self, gene_name: str) -> pd.DataFrame:
        """Get all diseases associated with a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_diseases(gene_name)
        )

    def get_pathways(self, gene_name: str) -> pd.DataFrame:
        """Get pathways associated with a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_pathways(gene_name)
        )

    def get_synonyms(self, gene_name: str) -> Dict[str, Any]:
        """Get target/gene synonyms and alternative names."""
        return asyncio.get_event_loop().run_until_complete(get_target_info(gene_name))

    def get_safety(self, gene_name: str) -> pd.DataFrame:
        """Get safety liabilities for a target."""
        return asyncio.get_event_loop().run_until_complete(get_target_safety(gene_name))

    def get_pharmacogenomics(self, gene_name: str) -> pd.DataFrame:
        """Get pharmacogenomics (PGx) entries for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_pharmacogenomics(gene_name)
        )

    def get_credible_sets(self, gene_name: str) -> pd.DataFrame:
        """Get molQTL credible sets for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_credible_sets(gene_name)
        )

    def get_depmap(self, gene_name: str) -> pd.DataFrame:
        """Get Cancer DepMap essentiality scores for a target."""
        return asyncio.get_event_loop().run_until_complete(get_target_depmap(gene_name))

    def get_gene_ontology(self, gene_name: str) -> pd.DataFrame:
        """Get Gene Ontology (GO) terms for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_gene_ontology(gene_name)
        )

    def get_constraint(self, gene_name: str) -> pd.DataFrame:
        """Get mutational constraint scores (gnomAD) for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_constraint(gene_name)
        )

    def get_hallmarks(self, gene_name: str) -> pd.DataFrame:
        """Get cancer hallmarks for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_hallmarks(gene_name)
        )

    def get_mouse_phenotypes(self, gene_name: str) -> pd.DataFrame:
        """Get mouse phenotype models for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_mouse_phenotypes(gene_name)
        )

    def get_homologues(self, gene_name: str) -> pd.DataFrame:
        """Get comparative genomics (homologues) for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_homologues(gene_name)
        )

    def get_expression(self, gene_name: str) -> pd.DataFrame:
        """Get tissue/RNA/protein expression data for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_expression(gene_name)
        )

    def get_tractability(self, gene_name: str) -> pd.DataFrame:
        """Get tractability assessments for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_tractability(gene_name)
        )

    def get_subcellular_locations(self, gene_name: str) -> pd.DataFrame:
        """Get subcellular location annotations for a target."""
        return asyncio.get_event_loop().run_until_complete(
            get_target_subcellular_locations(gene_name)
        )

    def gather_evidence(self, gene_name: str) -> Dict[str, Any]:
        """
        Full evidence-gathering pipeline for a target query.
        Returns a structured dict with drugs, diseases, pathways, synonyms.
        """
        return asyncio.get_event_loop().run_until_complete(
            self._gather_evidence_async(gene_name)
        )

    async def _gather_evidence_async(self, gene_name: str) -> Dict[str, Any]:
        try:
            target_id, resolved_name = await resolve_target_id(gene_name)
        except OpenTargetsNotFound:
            return {
                "status": "not_found",
                "gene_name": gene_name,
                "drugs_diseases_df": pd.DataFrame(),
                "pathways_df": pd.DataFrame(),
                "synonyms": [],
                "description": "",
            }

        (
            df_drugs_diseases,
            df_pathways,
            target_info,
            df_safety,
            df_pharmacogenomics,
            df_credible_sets,
            df_depmap,
            df_gene_ontology,
            df_constraint,
            df_hallmarks,
            df_mouse_phenotypes,
            df_homologues,
            df_expression,
            df_tractability,
            df_subcellular_locations,
        ) = await asyncio.gather(
            get_target_drugs_and_diseases(gene_name),
            get_target_pathways(gene_name),
            get_target_info(gene_name),
            get_target_safety(gene_name),
            get_target_pharmacogenomics(gene_name),
            get_target_credible_sets(gene_name),
            get_target_depmap(gene_name),
            get_target_gene_ontology(gene_name),
            get_target_constraint(gene_name),
            get_target_hallmarks(gene_name),
            get_target_mouse_phenotypes(gene_name),
            get_target_homologues(gene_name),
            get_target_expression(gene_name),
            get_target_tractability(gene_name),
            get_target_subcellular_locations(gene_name),
        )

        return {
            "status": "success",
            "target_id": target_id,
            "gene_name": resolved_name,
            "drugs_diseases_df": df_drugs_diseases,
            "pathways_df": df_pathways,
            "synonyms": target_info.get("combined", []),
            "description": target_info.get("description", ""),
            "row_count": len(df_drugs_diseases),
            "safety_df": df_safety,
            "pharmacogenomics_df": df_pharmacogenomics,
            "credible_sets_df": df_credible_sets,
            "depmap_df": df_depmap,
            "gene_ontology_df": df_gene_ontology,
            "constraint_df": df_constraint,
            "hallmarks_df": df_hallmarks,
            "mouse_phenotypes_df": df_mouse_phenotypes,
            "homologues_df": df_homologues,
            "expression_df": df_expression,
            "tractability_df": df_tractability,
            "subcellular_locations_df": df_subcellular_locations,
        }
