# opentarget/disease_data.py

import asyncio
import logging
from typing import Any, Dict, List

import pandas as pd

from .client import OTGraphQLClient
from .ot_config import OTClientConfig
from .dataframe_utils import empty_df, ensure_cols
from .graphql import (
    DISEASE_DRUGS_QUERY,
    DISEASE_TARGETS_PAGED_QUERY,
)
from .resolvers import resolve_disease_id

logger = logging.getLogger(__name__)

_cfg = OTClientConfig()
_ot = OTGraphQLClient(_cfg)

# ──────────────────────────────────────────────────────────────
# GraphQL query strings
# ──────────────────────────────────────────────────────────────

FULL_DISEASE_QUERY = """
query FullDiseaseQuery($efoId: String!) {
  disease(efoId: $efoId) {
    id
    name
    description

    drugAndClinicalCandidates {
      rows {
        drug {
          id
          name
          drugType
          synonyms
          tradeNames
        }
        maxClinicalStage
        clinicalReports {
          trialOverallStatus
          trialStartDate
        }
      }
    }

    phenotypes {
      rows {
        phenotypeHPO {
          id
          name
          description
        }
        evidence {
          resource
          aspect
          bioCuration
          frequency
          evidenceType
        }
      }
    }

    associatedTargets(enableIndirect: true) {
      count
      rows {
        score
        target {
          id
          approvedSymbol
          approvedName
          biotype
        }
        datasourceScores {
          id
          score
        }
      }
    }

    synonyms {
      relation
      terms
    }

    obsoleteTerms

    therapeuticAreas {
      id
      name
    }
  }
}
"""

DISEASE_GWAS_QUERY = """
query GWASBatchQuery($efoId: String!, $targetIds: [String!]!, $cursor: String) {
  disease(efoId: $efoId) {
    id
    name
    evidences(
      ensemblIds: $targetIds
      datasourceIds: ["gwas_catalog", "finngen", "ukb_ppp_eur"]
      size: 500
      cursor: $cursor
    ) {
      count
      cursor
      rows {
        score
        variantRsId
        studyId
        pValueMantissa
        pValueExponent
        beta
        oddsRatio
        oddsRatioConfidenceIntervalLower
        oddsRatioConfidenceIntervalUpper
        datasourceId
        datatypeId
        target {
          id
          approvedSymbol
          approvedName
        }
        variant {
          id
        }
      }
    }
  }
}
"""

# ──────────────────────────────────────────────────────────────
# Private helpers
# ──────────────────────────────────────────────────────────────


def _statuses_from_reports(reports: List[Dict[str, Any]]) -> str | None:
    statuses = sorted(
        {
            (r.get("trialOverallStatus") or "").strip()
            for r in (reports or [])
            if (r.get("trialOverallStatus") or "").strip()
        }
    )
    return "; ".join(statuses) if statuses else None


def _mechanism_from_drug(drug: Dict[str, Any]) -> str | None:
    moa_rows = ((drug.get("mechanismsOfAction") or {}).get("rows")) or []
    moas = sorted(
        {
            (row.get("mechanismOfAction") or "").strip()
            for row in moa_rows
            if (row.get("mechanismOfAction") or "").strip()
        }
    )
    return "; ".join(moas) if moas else None


def _targets_from_drug(drug: Dict[str, Any]) -> tuple:
    """Extract first target gene_id and gene_name from drug MOA rows."""
    moa_rows = ((drug.get("mechanismsOfAction") or {}).get("rows")) or []
    for row in moa_rows:
        for t in row.get("targets") or []:
            gene_id = t.get("id")
            gene_name = t.get("approvedSymbol") or t.get("approvedName")
            if gene_id:
                return gene_id, gene_name
    return None, None


_DRUG_EXTRA_COLS = [
    "indication_id",
    "indication_name",
    "drug_id",
    "drug_name",
    "gene_id",
    "gene_name",
    "phase",
    "status",
    "drug_type",
    "mechanism_of_action",
]

_GWAS_BATCH_SIZE = 200  # max target IDs per GWAS request to avoid 413

# ──────────────────────────────────────────────────────────────
# Private fetchers  (original)
# ──────────────────────────────────────────────────────────────


async def _get_disease_drugs(disease_id: str, disease_name: str) -> pd.DataFrame:
    """Fetch all drugs for a disease via drugAndClinicalCandidates."""
    data = await _ot.run(DISEASE_DRUGS_QUERY, {"efoId": disease_id})
    rows = (
        ((data.get("disease") or {}).get("drugAndClinicalCandidates") or {}).get("rows")
    ) or []
    if not rows:
        return empty_df(extra_cols=_DRUG_EXTRA_COLS)

    recs: List[Dict[str, Any]] = []
    for r in rows:
        drug = r.get("drug") or {}
        reports = r.get("clinicalReports") or []
        gene_id, gene_name = _targets_from_drug(drug)
        recs.append(
            {
                "disease_id": disease_id,
                "disease_name": disease_name,
                "indication_id": r.get("id") or disease_id,
                "indication_name": disease_name,
                "drug_id": drug.get("id"),
                "drug_name": drug.get("name"),
                "gene_id": gene_id,
                "gene_name": gene_name,
                "phase": r.get("maxClinicalStage"),
                "status": _statuses_from_reports(reports),
                "drug_type": drug.get("drugType"),
                "mechanism_of_action": _mechanism_from_drug(drug),
            }
        )
    return pd.DataFrame.from_records(recs)


async def _get_disease_target_scores(disease_id: str) -> pd.DataFrame:
    """Fetch ALL target association scores for a disease using paged queries."""
    all_rows: List[Dict[str, Any]] = []
    index = 0
    total = None

    while True:
        data = await _ot.run(
            DISEASE_TARGETS_PAGED_QUERY,
            {"id": disease_id, "index": index, "size": _cfg.page_size},
        )
        disease = data.get("disease") or {}
        assoc = disease.get("associatedTargets") or {}
        rows = assoc.get("rows") or []
        total = assoc.get("count")
        if not rows:
            break
        all_rows.extend(rows)
        if total is not None and len(all_rows) >= total:
            break
        index += 1

    if not all_rows:
        return pd.DataFrame(columns=["gene_id", "gene_name", "association_score"])

    return pd.DataFrame.from_records(
        [
            {
                "gene_id": (r.get("target") or {}).get("id"),
                "gene_name": (r.get("target") or {}).get("approvedSymbol")
                or (r.get("target") or {}).get("approvedName"),
                "association_score": r.get("score"),
            }
            for r in all_rows
        ]
    )


# ──────────────────────────────────────────────────────────────
# New private fetchers  (full query + GWAS)
# ──────────────────────────────────────────────────────────────


async def _get_full_disease_data(
    disease_id: str, disease_name: str
) -> Dict[str, pd.DataFrame]:
    """
    Run FULL_DISEASE_QUERY and parse results into three DataFrames:
      - 'drugs'     : drug & clinical candidate rows
      - 'phenotypes': HPO phenotype / symptom rows
      - 'targets'   : associated targets with scores
    """
    data = await _ot.run(FULL_DISEASE_QUERY, {"efoId": disease_id})
    disease = data.get("disease") or {}

    # ── drugs ──────────────────────────────────────────────
    drug_rows = (disease.get("drugAndClinicalCandidates") or {}).get("rows") or []
    drug_recs = []
    for r in drug_rows:
        drug = r.get("drug") or {}
        reports = r.get("clinicalReports") or []
        drug_recs.append(
            {
                "disease_id": disease_id,
                "disease_name": disease_name,
                "drug_id": drug.get("id"),
                "drug_name": drug.get("name"),
                "drug_type": drug.get("drugType"),
                "synonyms": "; ".join(drug.get("synonyms") or []),
                "trade_names": "; ".join(drug.get("tradeNames") or []),
                "max_clinical_stage": r.get("maxClinicalStage"),
                "trial_status": _statuses_from_reports(reports),
                "study_start_date": (
                    reports[0].get("trialStartDate") if reports else None
                ),
            }
        )
    df_drugs = pd.DataFrame.from_records(drug_recs) if drug_recs else pd.DataFrame()

    # ── phenotypes / clinical signs & symptoms ─────────────
    pheno_rows = (disease.get("phenotypes") or {}).get("rows") or []
    pheno_recs = []
    for r in pheno_rows:
        hpo = r.get("phenotypeHPO") or {}
        evidences = r.get("evidence") or []
        # Each phenotype row can have multiple evidence entries
        if evidences:
            for ev in evidences:
                pheno_recs.append(
                    {
                        "disease_id": disease_id,
                        "disease_name": disease_name,
                        "hpo_id": hpo.get("id"),
                        "hpo_name": hpo.get("name"),
                        "hpo_description": hpo.get("description"),
                        "aspect": ev.get("aspect"),
                        "evidence_type": ev.get("evidenceType"),
                        "resource": ev.get("resource"),
                        "frequency": ev.get("frequency"),
                    }
                )
        else:
            pheno_recs.append(
                {
                    "disease_id": disease_id,
                    "disease_name": disease_name,
                    "hpo_id": hpo.get("id"),
                    "hpo_name": hpo.get("name"),
                    "hpo_description": hpo.get("description"),
                    "aspect": None,
                    "evidence_type": None,
                    "resource": None,
                    "frequency": None,
                }
            )
    df_phenotypes = (
        pd.DataFrame.from_records(pheno_recs) if pheno_recs else pd.DataFrame()
    )

    # ── associated targets ─────────────────────────────────
    target_rows = (disease.get("associatedTargets") or {}).get("rows") or []
    target_recs = []
    for r in target_rows:
        tgt = r.get("target") or {}
        datasources = r.get("datasourceScores") or []
        target_recs.append(
            {
                "disease_id": disease_id,
                "disease_name": disease_name,
                "gene_id": tgt.get("id"),
                "gene_name": tgt.get("approvedSymbol"),
                "gene_full_name": tgt.get("approvedName"),
                "biotype": tgt.get("biotype"),
                "association_score": r.get("score"),
                "datasources": str(
                    [{"id": d.get("id"), "score": d.get("score")} for d in datasources]
                ),
            }
        )
    df_targets = (
        pd.DataFrame.from_records(target_recs) if target_recs else pd.DataFrame()
    )

    return {"drugs": df_drugs, "phenotypes": df_phenotypes, "targets": df_targets}


async def _get_disease_gwas(
    disease_id: str, disease_name: str, target_ids: List[str]
) -> pd.DataFrame:
    """Paginated GWAS evidence fetch for a batch of target IDs.

    Sends target IDs in batches of _GWAS_BATCH_SIZE to avoid 413 errors.
    """
    all_rows: List[Dict[str, Any]] = []

    for batch_start in range(0, len(target_ids), _GWAS_BATCH_SIZE):
        batch = target_ids[batch_start : batch_start + _GWAS_BATCH_SIZE]
        cursor = None

        while True:
            data = await _ot.run(
                DISEASE_GWAS_QUERY,
                {"efoId": disease_id, "targetIds": batch, "cursor": cursor},
            )
            evidences = (data.get("disease") or {}).get("evidences") or {}
            rows = evidences.get("rows") or []
            cursor = evidences.get("cursor")

            if not rows:
                break

            for r in rows:
                tgt = r.get("target") or {}
                variant = r.get("variant") or {}
                all_rows.append(
                    {
                        "disease_id": disease_id,
                        "disease_name": disease_name,
                        "gene_id": tgt.get("id"),
                        "gene_name": tgt.get("approvedSymbol"),
                        "gene_full_name": tgt.get("approvedName"),
                        "variant_id": variant.get("id"),
                        "variant_rsid": r.get("variantRsId"),
                        "study_id": r.get("studyId"),
                        "p_value_mantissa": r.get("pValueMantissa"),
                        "p_value_exponent": r.get("pValueExponent"),
                        "beta": r.get("beta"),
                        "odds_ratio": r.get("oddsRatio"),
                        "ci_lower": r.get("oddsRatioConfidenceIntervalLower"),
                        "ci_upper": r.get("oddsRatioConfidenceIntervalUpper"),
                        "evidence_score": r.get("score"),
                        "datasource_id": r.get("datasourceId"),
                        "datatype_id": r.get("datatypeId"),
                    }
                )

            if not cursor:
                break

    if not all_rows:
        return pd.DataFrame()

    df = pd.DataFrame.from_records(all_rows)
    df["p_value"] = df["p_value_mantissa"] * (10 ** df["p_value_exponent"])
    return df.sort_values("p_value").reset_index(drop=True)


# ──────────────────────────────────────────────────────────────
# Public API  (original functions — unchanged)
# ──────────────────────────────────────────────────────────────


async def get_disease_drugs(disease_name_or_id: str) -> pd.DataFrame:
    """Get all drugs associated with a disease."""
    disease_id, disease_name = await resolve_disease_id(disease_name_or_id)
    return await _get_disease_drugs(disease_id, disease_name)


async def get_disease_targets(disease_name_or_id: str) -> pd.DataFrame:
    """Get all target association scores for a disease."""
    disease_id, disease_name = await resolve_disease_id(disease_name_or_id)
    df = await _get_disease_target_scores(disease_id)
    df["disease_id"] = disease_id
    df["disease_name"] = disease_name
    return df


async def get_disease_combined_knowledge(disease_name_or_id: str) -> pd.DataFrame:
    """Combined: disease drugs merged with target association scores."""
    disease_id, disease_name = await resolve_disease_id(disease_name_or_id)

    df_drugs, df_scores = await asyncio.gather(
        _get_disease_drugs(disease_id, disease_name),
        _get_disease_target_scores(disease_id),
    )

    extra = [
        "phase",
        "status",
        "drug_type",
        "mechanism_of_action",
        "association_score",
        "indication_id",
        "indication_name",
    ]

    if df_drugs.empty:
        return ensure_cols(df_drugs, extra_cols=extra)

    if df_scores.empty or "gene_id" not in df_drugs.columns:
        df_drugs["association_score"] = None
        return ensure_cols(df_drugs, extra_cols=extra)

    df = df_drugs.merge(
        df_scores[["gene_id", "association_score"]], on="gene_id", how="left"
    )
    return ensure_cols(df, extra_cols=extra)


# ──────────────────────────────────────────────────────────────
# Public API  (new functions)
# ──────────────────────────────────────────────────────────────


async def get_disease_phenotypes(disease_name_or_id: str) -> pd.DataFrame:
    """Get all HPO phenotypes / clinical signs & symptoms for a disease."""
    disease_id, disease_name = await resolve_disease_id(disease_name_or_id)
    result = await _get_full_disease_data(disease_id, disease_name)
    return result["phenotypes"]


async def get_disease_gwas(disease_name_or_id: str) -> pd.DataFrame:
    """
    Get GWAS evidence for all targets associated with a disease.
    Step 1 — fetch all target IDs via paged associatedTargets.
    Step 2 — batch fetch GWAS evidence (paginated) for those targets.
    """
    disease_id, disease_name = await resolve_disease_id(disease_name_or_id)
    df_targets = await _get_disease_target_scores(disease_id)

    if df_targets.empty or "gene_id" not in df_targets.columns:
        logger.warning("No targets found for disease: %s", disease_name)
        return pd.DataFrame()

    target_ids = df_targets["gene_id"].dropna().unique().tolist()
    logger.info("Fetching GWAS for %d targets in '%s'", len(target_ids), disease_name)
    return await _get_disease_gwas(disease_id, disease_name, target_ids)


async def get_disease_full(disease_name_or_id: str) -> Dict[str, pd.DataFrame]:
    """
    Master function — fetches everything in parallel:
      - drugs          : drug & clinical candidates
      - phenotypes     : HPO clinical signs & symptoms
      - targets        : associated targets with scores
      - gwas           : genome-wide association evidence
      - legacy_drugs   : original drugAndClinicalCandidates (with MOA)
      - legacy_targets : original paged target scores

    Returns a dict of DataFrames keyed by data type.
    """
    disease_id, disease_name = await resolve_disease_id(disease_name_or_id)

    # Run all independent fetches concurrently
    full_data, df_legacy_drugs, df_legacy_targets = await asyncio.gather(
        _get_full_disease_data(disease_id, disease_name),
        _get_disease_drugs(disease_id, disease_name),
        _get_disease_target_scores(disease_id),
    )

    # GWAS needs target IDs from legacy targets — run after
    target_ids = df_legacy_targets["gene_id"].dropna().unique().tolist()
    df_gwas = await _get_disease_gwas(disease_id, disease_name, target_ids)

    return {
        "drugs": full_data["drugs"],  # from FullDiseaseQuery
        "phenotypes": full_data["phenotypes"],  # HPO signs & symptoms
        "targets": full_data["targets"],  # targets + scores
        "gwas": df_gwas,  # GWAS evidence
        "legacy_drugs": df_legacy_drugs,  # original drugs (with MOA)
        "legacy_targets": df_legacy_targets,  # original paged scores
    }


async def get_disease_synonyms(disease_name_or_id: str) -> pd.DataFrame:
    """
    Get all synonyms, obsolete terms, and ontology info for a disease.
    """
    disease_id, disease_name = await resolve_disease_id(disease_name_or_id)

    data = await _ot.run(FULL_DISEASE_QUERY, {"efoId": disease_id})
    disease = data.get("disease") or {}

    # synonyms — each relation has multiple terms
    synonym_rows = disease.get("synonyms") or []
    recs = []
    for s in synonym_rows:
        relation = s.get("relation")
        for term in s.get("terms") or []:
            recs.append(
                {
                    "disease_id": disease_id,
                    "disease_name": disease_name,
                    "relation": relation,  # e.g. "hasExactSynonym"
                    "synonym": term,
                    "type": "synonym",
                }
            )

    # obsolete terms
    for term in disease.get("obsoleteTerms") or []:
        recs.append(
            {
                "disease_id": disease_id,
                "disease_name": disease_name,
                "relation": "obsolete",
                "synonym": term,
                "type": "obsolete",
            }
        )

    return pd.DataFrame.from_records(recs) if recs else pd.DataFrame()
