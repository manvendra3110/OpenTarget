# agents/researcher_agent.py

import asyncio
import logging
import re

import nest_asyncio

nest_asyncio.apply()

from core.schemas import EvidenceItem

logger = logging.getLogger(__name__)

# Common stop words to filter out when extracting candidate terms
_STOP_WORDS = frozenset(
    "what which who whom how where when why is are was were be been being "
    "have has had do does did will would shall should may might can could "
    "a an the and but or nor for yet so at by from in into of on to with "
    "about above after before during through between against among "
    "it its this that these those i me my we our you your he him his she her "
    "they them their all each some any no not very also just more most than "
    "give list get show find tell me please".split()
)


class ResearcherAgent:
    def __init__(self, disease_tool, drug_tool, target_tool):
        self.disease_tool = disease_tool
        self.drug_tool = drug_tool
        self.target_tool = target_tool

    def gather_evidence(self, user_query: str):
        """
        Extract biomedical entities from the query using OpenTargets mapIds,
        then gather evidence from the appropriate domain tools.
        """
        # Step 1: Extract and resolve entities from the query
        resolved = self._extract_entities(user_query)
        logger.info("Resolved entities from query: %s", resolved)

        if not resolved:
            logger.warning("No entities could be resolved from query: %s", user_query)
            return []

        evidence = []

        # Step 2: Route to appropriate tools based on resolved entity types
        for entity in resolved:
            etype = entity.get("type")
            entity_name = entity.get("surface_form") or ""

            if etype == "disease":
                evidence.extend(self._gather_disease_evidence(entity_name))
            elif etype == "drug":
                evidence.extend(self._gather_drug_evidence(entity_name))
            elif etype == "target":
                evidence.extend(self._gather_target_evidence(entity_name))

        return evidence

    def _extract_entities(self, user_query: str):
        """
        Extract biomedical entity terms from a natural language query
        and resolve them via OpenTargets mapIds.
        """
        return asyncio.get_event_loop().run_until_complete(
            self._extract_entities_async(user_query)
        )

    async def _extract_entities_async(self, user_query: str):
        from opentarget.resolvers import resolve_entity

        # Try the full query first (works for short queries like "breast cancer")
        full_result = await resolve_entity(user_query)
        if full_result and full_result.get("id") and full_result.get("type"):
            return [full_result]

        # Extract candidate terms by removing stop words and trying n-grams
        candidates = self._extract_candidate_terms(user_query)
        logger.info("Candidate terms from query: %s", candidates)

        resolved = []
        seen_ids = set()

        for term in candidates:
            result = await resolve_entity(term)
            if result and result.get("id") and result.get("type"):
                if result["id"] not in seen_ids:
                    seen_ids.add(result["id"])
                    resolved.append(result)

        return resolved

    @staticmethod
    def _extract_candidate_terms(query: str):
        """
        Extract candidate biomedical terms from a query by:
        1. Cleaning the query
        2. Generating meaningful n-grams (bigrams, trigrams, then unigrams)
        """
        # Clean query: keep only alphanumeric, hyphens, slashes, spaces
        cleaned = re.sub(r"[^\w\s\-/]", " ", query)
        words = [
            w for w in cleaned.split() if w.lower() not in _STOP_WORDS and len(w) > 1
        ]

        candidates = []

        # Trigrams first (most specific)
        for i in range(len(words) - 2):
            candidates.append(" ".join(words[i : i + 3]))

        # Bigrams
        for i in range(len(words) - 1):
            candidates.append(" ".join(words[i : i + 2]))

        # Individual words (least specific)
        candidates.extend(words)

        return candidates

    def _gather_disease_evidence(self, query: str):
        evidence = []
        try:
            result = self.disease_tool.gather_evidence(query)
            if result.get("status") == "success":
                evidence.append(
                    EvidenceItem(
                        source="OpenTargets",
                        title=f"Disease match: {result['disease_name']}",
                        content={
                            "id": result["disease_id"],
                            "name": result["disease_name"],
                        },
                        confidence=0.95,
                    )
                )
                df = result.get("combined_df")
                if df is not None and not df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Disease combined knowledge for {result['disease_name']}",
                            content=df,
                            confidence=0.90,
                            metadata={
                                "disease_id": result["disease_id"],
                                "disease_name": result["disease_name"],
                                "synonyms": result.get("synonyms", []),
                                "description": result.get("description", ""),
                            },
                        )
                    )
                # Phenotypes / clinical signs & symptoms
                phenotypes_df = result.get("phenotypes_df")
                if phenotypes_df is not None and not phenotypes_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Phenotypes for {result['disease_name']}",
                            content=phenotypes_df,
                            confidence=0.85,
                            metadata={
                                "disease_id": result["disease_id"],
                                "data_type": "phenotypes",
                            },
                        )
                    )
                # GWAS evidence
                gwas_df = result.get("gwas_df")
                if gwas_df is not None and not gwas_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"GWAS evidence for {result['disease_name']}",
                            content=gwas_df,
                            confidence=0.85,
                            metadata={
                                "disease_id": result["disease_id"],
                                "data_type": "gwas",
                            },
                        )
                    )
        except Exception as e:
            logger.warning("Disease evidence gathering failed: %s", e)
        return evidence

    def _gather_drug_evidence(self, query: str):
        evidence = []
        try:
            result = self.drug_tool.gather_evidence(query)
            if result.get("status") == "success":
                evidence.append(
                    EvidenceItem(
                        source="OpenTargets",
                        title=f"Drug match: {result['drug_name']}",
                        content={
                            "id": result["drug_id"],
                            "name": result["drug_name"],
                        },
                        confidence=0.95,
                    )
                )
                df = result.get("master_df")
                if df is not None and not df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Drug master data for {result['drug_name']}",
                            content=df,
                            confidence=0.90,
                            metadata={
                                "drug_id": result["drug_id"],
                                "drug_name": result["drug_name"],
                                "synonyms": result.get("synonyms", []),
                                "description": result.get("description", ""),
                            },
                        )
                    )
                # Drug profile
                profile_df = result.get("profile_df")
                if profile_df is not None and not profile_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Drug profile for {result['drug_name']}",
                            content=profile_df,
                            confidence=0.90,
                            metadata={
                                "drug_id": result["drug_id"],
                                "data_type": "profile",
                            },
                        )
                    )
                # Drug synonyms & trade names
                synonyms_df = result.get("synonyms_df")
                if synonyms_df is not None and not synonyms_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Synonyms & trade names for {result['drug_name']}",
                            content=synonyms_df,
                            confidence=0.90,
                            metadata={
                                "drug_id": result["drug_id"],
                                "data_type": "synonyms",
                            },
                        )
                    )
                # Drug safety warnings
                warnings_df = result.get("warnings_df")
                if warnings_df is not None and not warnings_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Safety warnings for {result['drug_name']}",
                            content=warnings_df,
                            confidence=0.85,
                            metadata={
                                "drug_id": result["drug_id"],
                                "data_type": "warnings",
                            },
                        )
                    )
                # Pharmacogenomics
                pgx_df = result.get("pharmacogenomics_df")
                if pgx_df is not None and not pgx_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Pharmacogenomics for {result['drug_name']}",
                            content=pgx_df,
                            confidence=0.85,
                            metadata={
                                "drug_id": result["drug_id"],
                                "data_type": "pharmacogenomics",
                            },
                        )
                    )
                # Adverse events
                ae_df = result.get("adverse_events_df")
                if ae_df is not None and not ae_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Adverse events for {result['drug_name']}",
                            content=ae_df,
                            confidence=0.85,
                            metadata={
                                "drug_id": result["drug_id"],
                                "data_type": "adverse_events",
                            },
                        )
                    )
        except Exception as e:
            logger.warning("Drug evidence gathering failed: %s", e)
        return evidence

    def _gather_target_evidence(self, query: str):
        evidence = []
        try:
            result = self.target_tool.gather_evidence(query)
            if result.get("status") == "success":
                evidence.append(
                    EvidenceItem(
                        source="OpenTargets",
                        title=f"Target match: {result['gene_name']}",
                        content={
                            "id": result["target_id"],
                            "name": result["gene_name"],
                        },
                        confidence=0.95,
                    )
                )
                df = result.get("drugs_diseases_df")
                if df is not None and not df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Target associations for {result['gene_name']}",
                            content=df,
                            confidence=0.90,
                            metadata={
                                "target_id": result["target_id"],
                                "gene_name": result["gene_name"],
                                "synonyms": result.get("synonyms", []),
                                "description": result.get("description", ""),
                            },
                        )
                    )
                pathways_df = result.get("pathways_df")
                if pathways_df is not None and not pathways_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Pathways for {result['gene_name']}",
                            content=pathways_df,
                            confidence=0.85,
                            metadata={"target_id": result["target_id"]},
                        )
                    )
                # Safety liabilities
                safety_df = result.get("safety_df")
                if safety_df is not None and not safety_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Safety liabilities for {result['gene_name']}",
                            content=safety_df,
                            confidence=0.85,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "safety",
                            },
                        )
                    )
                # Pharmacogenomics
                pgx_df = result.get("pharmacogenomics_df")
                if pgx_df is not None and not pgx_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Pharmacogenomics for {result['gene_name']}",
                            content=pgx_df,
                            confidence=0.85,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "pharmacogenomics",
                            },
                        )
                    )
                # Credible sets
                cs_df = result.get("credible_sets_df")
                if cs_df is not None and not cs_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Credible sets for {result['gene_name']}",
                            content=cs_df,
                            confidence=0.80,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "credible_sets",
                            },
                        )
                    )
                # DepMap essentiality
                depmap_df = result.get("depmap_df")
                if depmap_df is not None and not depmap_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"DepMap essentiality for {result['gene_name']}",
                            content=depmap_df,
                            confidence=0.85,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "depmap",
                            },
                        )
                    )
                # Gene Ontology
                go_df = result.get("gene_ontology_df")
                if go_df is not None and not go_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Gene Ontology for {result['gene_name']}",
                            content=go_df,
                            confidence=0.85,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "gene_ontology",
                            },
                        )
                    )
                # Genetic constraint
                constraint_df = result.get("constraint_df")
                if constraint_df is not None and not constraint_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Genetic constraint for {result['gene_name']}",
                            content=constraint_df,
                            confidence=0.85,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "constraint",
                            },
                        )
                    )
                # Cancer hallmarks
                hallmarks_df = result.get("hallmarks_df")
                if hallmarks_df is not None and not hallmarks_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Cancer hallmarks for {result['gene_name']}",
                            content=hallmarks_df,
                            confidence=0.85,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "hallmarks",
                            },
                        )
                    )
                # Mouse phenotypes
                mouse_df = result.get("mouse_phenotypes_df")
                if mouse_df is not None and not mouse_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Mouse phenotypes for {result['gene_name']}",
                            content=mouse_df,
                            confidence=0.80,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "mouse_phenotypes",
                            },
                        )
                    )
                # Homologues
                homologues_df = result.get("homologues_df")
                if homologues_df is not None and not homologues_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Homologues for {result['gene_name']}",
                            content=homologues_df,
                            confidence=0.80,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "homologues",
                            },
                        )
                    )
                # Expression
                expression_df = result.get("expression_df")
                if expression_df is not None and not expression_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Expression data for {result['gene_name']}",
                            content=expression_df,
                            confidence=0.85,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "expression",
                            },
                        )
                    )
                # Tractability
                tractability_df = result.get("tractability_df")
                if tractability_df is not None and not tractability_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Tractability for {result['gene_name']}",
                            content=tractability_df,
                            confidence=0.85,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "tractability",
                            },
                        )
                    )
                # Subcellular locations
                subcellular_df = result.get("subcellular_locations_df")
                if subcellular_df is not None and not subcellular_df.empty:
                    evidence.append(
                        EvidenceItem(
                            source="OpenTargets",
                            title=f"Subcellular locations for {result['gene_name']}",
                            content=subcellular_df,
                            confidence=0.80,
                            metadata={
                                "target_id": result["target_id"],
                                "data_type": "subcellular_locations",
                            },
                        )
                    )
        except Exception as e:
            logger.warning("Target evidence gathering failed: %s", e)
        return evidence
