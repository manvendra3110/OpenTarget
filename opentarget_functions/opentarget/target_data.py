# opentarget/target_data.py

import asyncio
import logging
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from .client import OTGraphQLClient
from .ot_config import OTClientConfig
from .dataframe_utils import empty_df, ensure_cols
from .graphql import (
    TARGET_ASSOC_PAGED_QUERY,
    TARGET_DRUGS_QUERY,
    TARGET_PATHWAYS_QUERY,
    TARGET_FULL_QUERY,
)
from .resolvers import resolve_target_id

logger = logging.getLogger(__name__)

_cfg = OTClientConfig()
_ot = OTGraphQLClient(_cfg)


def _statuses_from_reports(reports: List[Dict[str, Any]]) -> Optional[str]:
    statuses = sorted(
        {
            (r.get("trialOverallStatus") or "").strip()
            for r in (reports or [])
            if (r.get("trialOverallStatus") or "").strip()
        }
    )
    return "; ".join(statuses) if statuses else None


async def _fetch_target(gene_symbol_or_ensembl: str) -> Tuple[str, str, Dict[str, Any]]:
    """Resolve ID and run CompleteTargetQuery in one call."""
    target_id, target_name = await resolve_target_id(gene_symbol_or_ensembl)
    data = await _ot.run(TARGET_FULL_QUERY, {"ensemblId": target_id})
    tgt = data.get("target") or {}
    return target_id, target_name, tgt


async def _get_target_drug_rows(target_id: str) -> List[Dict[str, Any]]:
    """Fetch drug rows for a target via drugAndClinicalCandidates."""
    data = await _ot.run(TARGET_DRUGS_QUERY, {"id": target_id})
    rows = (
        ((data.get("target") or {}).get("drugAndClinicalCandidates") or {}).get("rows")
    ) or []

    normalized: List[Dict[str, Any]] = []
    for r in rows:
        drug = r.get("drug") or {}
        diseases = r.get("diseases") or []
        status = _statuses_from_reports(r.get("clinicalReports") or [])
        phase = r.get("maxClinicalStage")

        if not diseases:
            normalized.append(
                {
                    "phase": phase,
                    "status": status,
                    "disease": {},
                    "drug": drug,
                }
            )
            continue

        for d in diseases:
            disease_obj = d.get("disease") or {}
            normalized.append(
                {
                    "phase": phase,
                    "status": status,
                    "disease": {
                        "id": (disease_obj or {}).get("id"),
                        "name": (disease_obj or {}).get("name")
                        or d.get("diseaseFromSource"),
                    },
                    "drug": drug,
                }
            )
    return normalized


async def get_target_pathways(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch pathways associated with a target."""
    target_id, target_name = await resolve_target_id(gene_symbol_or_ensembl)

    data = await _ot.run(TARGET_PATHWAYS_QUERY, {"id": target_id})
    tgt = data.get("target") or {}
    rows = tgt.get("pathways") or []

    if not rows:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "pathway_id",
                "pathway_name",
                "top_level_term",
            ]
        )

    return pd.DataFrame.from_records(
        [
            {
                "gene_id": tgt.get("id") or target_id,
                "gene_name": tgt.get("approvedSymbol") or target_name,
                "pathway_id": p.get("pathwayId"),
                "pathway_name": p.get("pathway"),
                "top_level_term": p.get("topLevelTerm"),
            }
            for p in rows
        ]
    )


async def get_target_drugs_and_diseases(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch drugs, diseases, and mechanisms for a target with association scores."""
    target_id, target_name = await resolve_target_id(gene_symbol_or_ensembl)

    drug_rows_task = asyncio.create_task(_get_target_drug_rows(target_id))

    # Paged associated diseases for score map
    assoc_rows: List[Dict[str, Any]] = []
    index = 0
    total = None
    while True:
        assoc = await _ot.run(
            TARGET_ASSOC_PAGED_QUERY,
            {"id": target_id, "index": index, "size": _cfg.page_size},
        )
        assoc_block = (assoc.get("target") or {}).get("associatedDiseases") or {}
        rows = assoc_block.get("rows") or []
        total = assoc_block.get("count")
        if not rows:
            break
        assoc_rows.extend(rows)
        if total is not None and len(assoc_rows) >= total:
            break
        index += 1

    score_map = {(r.get("disease") or {}).get("id"): r.get("score") for r in assoc_rows}

    extra_cols = [
        "phase",
        "status",
        "action_types",
        "mechanism_of_action",
        "association_score",
    ]

    drug_rows = await drug_rows_task
    if not drug_rows:
        return empty_df(extra_cols=extra_cols)

    recs: List[Dict[str, Any]] = []
    for r in drug_rows:
        disease = r.get("disease") or {}
        drug = r.get("drug") or {}

        raw_moas = (drug.get("mechanismsOfAction") or {}).get("rows") or []
        valid_actions = set()
        valid_mechanisms = set()

        for m in raw_moas:
            moa_target_ids = {t.get("id") for t in (m.get("targets") or [])}
            if target_id in moa_target_ids:
                if m.get("actionType"):
                    valid_actions.add(m.get("actionType"))
                if m.get("mechanismOfAction"):
                    valid_mechanisms.add(m.get("mechanismOfAction"))

        recs.append(
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "drug_id": drug.get("id"),
                "drug_name": drug.get("name"),
                "disease_id": disease.get("id"),
                "disease_name": disease.get("name"),
                "phase": r.get("phase"),
                "status": r.get("status"),
                "action_types": (
                    ", ".join(sorted(valid_actions)) if valid_actions else None
                ),
                "mechanism_of_action": (
                    "; ".join(sorted(valid_mechanisms)) if valid_mechanisms else None
                ),
                "association_score": score_map.get(disease.get("id")),
            }
        )

    df = pd.DataFrame.from_records(recs)
    return ensure_cols(df, extra_cols=extra_cols)


async def get_target_diseases(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch ALL diseases associated with a target (no drug filtering)."""
    target_id, target_name = await resolve_target_id(gene_symbol_or_ensembl)

    all_rows: List[Dict[str, Any]] = []
    index = 0
    total = None

    while True:
        data = await _ot.run(
            TARGET_ASSOC_PAGED_QUERY,
            {"id": target_id, "index": index, "size": _cfg.page_size},
        )
        assoc = (data.get("target") or {}).get("associatedDiseases") or {}
        rows = assoc.get("rows") or []
        total = assoc.get("count")
        if not rows:
            break
        all_rows.extend(rows)
        if total is not None and len(all_rows) >= total:
            break
        index += 1

    if not all_rows:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "disease_id",
                "disease_name",
                "association_score",
            ]
        )

    return pd.DataFrame.from_records(
        [
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "disease_id": (r.get("disease") or {}).get("id"),
                "disease_name": (r.get("disease") or {}).get("name"),
                "association_score": r.get("score"),
            }
            for r in all_rows
        ]
    )


# ─────────────────────────────────────────────────────────────────────────────
# New public functions — one per query section
# ─────────────────────────────────────────────────────────────────────────────


async def get_target_safety(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch safety liabilities for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    rows = tgt.get("safetyLiabilities") or []

    if not rows:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "event",
                "event_id",
                "datasource",
                "literature",
                "url",
                "effect_direction",
                "effect_dosing",
                "tissue_id",
                "tissue_label",
                "cell_label",
                "cell_id",
                "cell_format",
                "study_name",
                "study_type",
                "study_description",
            ]
        )

    recs = []
    for r in rows:
        effects = r.get("effects") or [{}]
        biosamples = r.get("biosamples") or [{}]
        studies = r.get("studies") or [{}]

        for eff in effects:
            for bio in biosamples:
                for study in studies:
                    recs.append(
                        {
                            "gene_id": target_id,
                            "gene_name": target_name,
                            "event": r.get("event"),
                            "event_id": r.get("eventId"),
                            "datasource": r.get("datasource"),
                            "literature": r.get("literature"),
                            "url": r.get("url"),
                            "effect_direction": eff.get("direction"),
                            "effect_dosing": eff.get("dosing"),
                            "tissue_id": bio.get("tissueId"),
                            "tissue_label": bio.get("tissueLabel"),
                            "cell_label": bio.get("cellLabel"),
                            "cell_id": bio.get("cellId"),
                            "cell_format": bio.get("cellFormat"),
                            "study_name": study.get("name"),
                            "study_type": study.get("type"),
                            "study_description": study.get("description"),
                        }
                    )

    return pd.DataFrame.from_records(recs) if recs else pd.DataFrame()


async def get_target_pharmacogenomics(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch pharmacogenomics (PGx) entries for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    rows = tgt.get("pharmacogenomics") or []

    if not rows:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "datasource_id",
                "datatype_id",
                "evidence_level",
                "genotype",
                "genotype_id",
                "study_id",
                "variant_id",
                "variant_rs_id",
                "phenotype_text",
                "pgx_category",
                "is_direct_target",
                "drug_from_source",
                "drug_id",
            ]
        )

    recs = []
    for r in rows:
        drugs = r.get("drugs") or [{}]
        for d in drugs:
            recs.append(
                {
                    "gene_id": target_id,
                    "gene_name": target_name,
                    "datasource_id": r.get("datasourceId"),
                    "datatype_id": r.get("datatypeId"),
                    "evidence_level": r.get("evidenceLevel"),
                    "genotype": r.get("genotype"),
                    "genotype_id": r.get("genotypeId"),
                    "study_id": r.get("studyId"),
                    "variant_id": r.get("variantId"),
                    "variant_rs_id": r.get("variantRsId"),
                    "phenotype_text": r.get("phenotypeText"),
                    "pgx_category": r.get("pgxCategory"),
                    "is_direct_target": r.get("isDirectTarget"),
                    "drug_from_source": d.get("drugFromSource"),
                    "drug_id": d.get("drugId"),
                }
            )

    return pd.DataFrame.from_records(recs) if recs else pd.DataFrame()


async def get_target_credible_sets(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch molQTL credible sets for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    block = tgt.get("credibleSets") or {}
    rows = block.get("rows") or []

    if not rows:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "study_id",
                "study_locus_id",
                "variant_id",
                "pvalue_mantissa",
                "pvalue_exponent",
                "credible_set_log10bf",
                "beta",
                "std_error",
                "confidence",
            ]
        )

    return pd.DataFrame.from_records(
        [
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "study_id": r.get("studyId"),
                "study_locus_id": r.get("studyLocusId"),
                "variant_id": ((r.get("variant") or {}).get("id")),
                "pvalue_mantissa": r.get("pValueMantissa"),
                "pvalue_exponent": r.get("pValueExponent"),
                "credible_set_log10bf": r.get("credibleSetlog10BF"),
                "beta": r.get("beta"),
                "std_error": r.get("standardError"),
                "confidence": r.get("confidence"),
            }
            for r in rows
        ]
    )


async def get_target_depmap(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch Cancer DepMap essentiality scores for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    tissues = tgt.get("depMapEssentiality") or []

    recs = []
    for t in tissues:
        screens = t.get("screens") or []
        for s in screens:
            recs.append(
                {
                    "gene_id": target_id,
                    "gene_name": target_name,
                    "tissue_id": t.get("tissueId"),
                    "tissue_name": t.get("tissueName"),
                    "depmap_id": s.get("depmapId"),
                    "cell_line_name": s.get("cellLineName"),
                    "disease_cell_line_id": s.get("diseaseCellLineId"),
                    "disease_from_source": s.get("diseaseFromSource"),
                    "gene_effect": s.get("geneEffect"),
                    "expression": s.get("expression"),
                    "mutation": s.get("mutation"),
                }
            )

    if not recs:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "tissue_id",
                "tissue_name",
                "depmap_id",
                "cell_line_name",
                "disease_cell_line_id",
                "disease_from_source",
                "gene_effect",
                "expression",
                "mutation",
            ]
        )

    return pd.DataFrame.from_records(recs)


async def get_target_gene_ontology(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch Gene Ontology (GO) terms for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    rows = tgt.get("geneOntology") or []

    if not rows:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "go_id",
                "go_name",
                "aspect",
                "evidence",
                "gene_product",
                "source",
            ]
        )

    return pd.DataFrame.from_records(
        [
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "go_id": (r.get("term") or {}).get("id"),
                "go_name": (r.get("term") or {}).get("label"),
                "aspect": r.get("aspect"),
                "evidence": r.get("evidence"),
                "gene_product": r.get("geneProduct"),
                "source": r.get("source"),
            }
            for r in rows
        ]
    )


async def get_target_constraint(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch mutational constraint scores for a target (gnomAD)."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    rows = tgt.get("geneticConstraint") or []

    if not rows:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "constraint_type",
                "exp",
                "obs",
                "score",
                "oe",
                "oe_lower",
                "oe_upper",
                "upper_rank",
                "upper_bin",
                "upper_bin6",
            ]
        )

    return pd.DataFrame.from_records(
        [
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "constraint_type": r.get("constraintType"),
                "exp": r.get("exp"),
                "obs": r.get("obs"),
                "score": r.get("score"),
                "oe": r.get("oe"),
                "oe_lower": r.get("oeLower"),
                "oe_upper": r.get("oeUpper"),
                "upper_rank": r.get("upperRank"),
                "upper_bin": r.get("upperBin"),
                "upper_bin6": r.get("upperBin6"),
            }
            for r in rows
        ]
    )


async def get_target_hallmarks(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch cancer hallmarks for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    hallmarks = tgt.get("hallmarks") or {}
    attributes = hallmarks.get("attributes") or []
    cancer_hallmarks = hallmarks.get("cancerHallmarks") or []

    recs = []
    for a in attributes:
        recs.append(
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "hallmark_name": a.get("name"),
                "description": a.get("description"),
                "pmid": a.get("pmid"),
                "impact": None,
                "promote": None,
                "suppress": None,
            }
        )
    for c in cancer_hallmarks:
        recs.append(
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "hallmark_name": c.get("label"),
                "description": c.get("description"),
                "pmid": c.get("pmid"),
                "impact": c.get("impact"),
                "promote": None,
                "suppress": None,
            }
        )

    if not recs:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "hallmark_name",
                "description",
                "pmid",
                "impact",
                "promote",
                "suppress",
            ]
        )

    return pd.DataFrame.from_records(recs)


async def get_target_mouse_phenotypes(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch mouse phenotype models for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    rows = tgt.get("mousePhenotypes") or []

    recs = []
    for r in rows:
        classes = r.get("modelPhenotypeClasses") or [{}]
        models = r.get("biologicalModels") or [{}]
        for cls in classes:
            for mdl in models:
                recs.append(
                    {
                        "gene_id": target_id,
                        "gene_name": target_name,
                        "phenotype_id": r.get("modelPhenotypeId"),
                        "phenotype_label": r.get("modelPhenotypeLabel"),
                        "phenotype_class_id": cls.get("id"),
                        "phenotype_class_label": cls.get("label"),
                        "target_in_model": r.get("targetInModel"),
                        "target_in_model_ensembl_id": r.get("targetInModelEnsemblId"),
                        "target_in_model_mgi_id": r.get("targetInModelMgiId"),
                        "model_id": mdl.get("id"),
                        "allelic_composition": mdl.get("allelicComposition"),
                        "genetic_background": mdl.get("geneticBackground"),
                        "literature": mdl.get("literature"),
                    }
                )

    if not recs:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "phenotype_id",
                "phenotype_label",
                "phenotype_class_id",
                "phenotype_class_label",
                "target_in_model",
                "target_in_model_ensembl_id",
                "target_in_model_mgi_id",
                "model_id",
                "allelic_composition",
                "genetic_background",
                "literature",
            ]
        )

    return pd.DataFrame.from_records(recs)


async def get_target_homologues(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch comparative genomics (homologues) for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    rows = tgt.get("homologues") or []

    if not rows:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "species_id",
                "species_name",
                "homology_type",
                "target_gene_id",
                "target_gene_symbol",
                "query_pct_identity",
                "target_pct_identity",
                "is_high_confidence",
            ]
        )

    return pd.DataFrame.from_records(
        [
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "species_id": r.get("speciesId"),
                "species_name": r.get("speciesName"),
                "homology_type": r.get("homologyType"),
                "target_gene_id": r.get("targetGeneId"),
                "target_gene_symbol": r.get("targetGeneSymbol"),
                "query_pct_identity": r.get("queryPercentageIdentity"),
                "target_pct_identity": r.get("targetPercentageIdentity"),
                "is_high_confidence": r.get("isHighConfidence"),
            }
            for r in rows
        ]
    )


async def get_target_expression(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch tissue/RNA/protein expression data for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    rows = tgt.get("expressions") or []

    recs = []
    for r in rows:
        tissue = r.get("tissue") or {}
        rna = r.get("rna") or {}
        protein = r.get("protein") or {}
        cell_types = protein.get("cellType") or [{}]

        for ct in cell_types:
            recs.append(
                {
                    "gene_id": target_id,
                    "gene_name": target_name,
                    "tissue_id": tissue.get("id"),
                    "tissue_label": tissue.get("label"),
                    "anatomical_systems": ", ".join(
                        tissue.get("anatomicalSystems") or []
                    ),
                    "organs": ", ".join(tissue.get("organs") or []),
                    "rna_value": rna.get("value"),
                    "rna_zscore": rna.get("zscore"),
                    "rna_unit": rna.get("unit"),
                    "rna_level": rna.get("level"),
                    "protein_level": protein.get("level"),
                    "protein_reliability": protein.get("reliability"),
                    "cell_type_name": ct.get("name"),
                    "cell_type_level": ct.get("level"),
                    "cell_type_reliability": ct.get("reliability"),
                }
            )

    if not recs:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "tissue_id",
                "tissue_label",
                "anatomical_systems",
                "organs",
                "rna_value",
                "rna_zscore",
                "rna_unit",
                "rna_level",
                "protein_level",
                "protein_reliability",
                "cell_type_name",
                "cell_type_level",
                "cell_type_reliability",
            ]
        )

    return pd.DataFrame.from_records(recs)


async def get_target_tractability(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch tractability assessments for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    rows = tgt.get("tractability") or []

    if not rows:
        return pd.DataFrame(
            columns=["gene_id", "gene_name", "modality", "label", "value"]
        )

    return pd.DataFrame.from_records(
        [
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "modality": r.get("modality"),
                "label": r.get("label"),
                "value": r.get("value"),
            }
            for r in rows
        ]
    )


async def get_target_subcellular_locations(gene_symbol_or_ensembl: str) -> pd.DataFrame:
    """Fetch subcellular location annotations for a target."""
    target_id, target_name, tgt = await _fetch_target(gene_symbol_or_ensembl)
    rows = tgt.get("subcellularLocations") or []

    if not rows:
        return pd.DataFrame(
            columns=[
                "gene_id",
                "gene_name",
                "source",
                "term_sl",
                "location",
            ]
        )

    return pd.DataFrame.from_records(
        [
            {
                "gene_id": target_id,
                "gene_name": target_name,
                "source": r.get("source"),
                "term_sl": r.get("termSL"),
                "location": r.get("location"),
            }
            for r in rows
        ]
    )
