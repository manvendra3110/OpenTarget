# opentarget/drug_data.py

import asyncio
import logging
from typing import Any, Dict, List

import pandas as pd

from .client import OTGraphQLClient
from .ot_config import OTClientConfig
from .dataframe_utils import empty_df, ensure_cols
from .graphql import (
    DRUG_INDICATIONS_QUERY,
    DRUG_MOA_QUERY,
    DRUG_PROFILE_QUERY,
    DRUG_FULL_QUERY,
)
from .resolvers import resolve_drug_id

logger = logging.getLogger(__name__)

_cfg = OTClientConfig()
_ot = OTGraphQLClient(_cfg)


def _statuses_from_reports(reports: List[Dict[str, Any]]) -> str | None:
    statuses = sorted(
        {
            (r.get("trialOverallStatus") or "").strip()
            for r in (reports or [])
            if (r.get("trialOverallStatus") or "").strip()
        }
    )
    return "; ".join(statuses) if statuses else None


def _parse_drug_indications(
    rows: List[Dict[str, Any]],
    drug_id: str,
    drug_name: str,
) -> pd.DataFrame:
    if not rows:
        return empty_df(extra_cols=["phase", "status"])

    recs: List[Dict[str, Any]] = []
    for r in rows:
        disease = r.get("disease") or {}
        reports = r.get("clinicalReports") or []
        recs.append(
            {
                "gene_id": None,
                "gene_name": None,
                "drug_id": drug_id,
                "drug_name": drug_name,
                "disease_id": disease.get("id"),
                "disease_name": disease.get("name"),
                "phase": r.get("maxClinicalStage"),
                "status": _statuses_from_reports(reports),
            }
        )
    return ensure_cols(pd.DataFrame.from_records(recs), extra_cols=["phase", "status"])


async def get_drug_indications(drug_name_or_id: str) -> pd.DataFrame:
    """Fetch all disease indications for a drug."""
    drug_id, drug_name = await resolve_drug_id(drug_name_or_id)
    data = await _ot.run(DRUG_INDICATIONS_QUERY, {"chemblId": drug_id})
    rows = (((data.get("drug") or {}).get("indications") or {}).get("rows")) or []
    return _parse_drug_indications(rows, drug_id, drug_name)


async def get_drug_mechanisms(drug_name_or_id: str) -> pd.DataFrame:
    """Fetch mechanisms of action for a drug."""
    drug_id, drug_name = await resolve_drug_id(drug_name_or_id)
    data = await _ot.run(DRUG_MOA_QUERY, {"chemblId": drug_id})
    drug = data.get("drug") or {}
    rows = ((drug.get("mechanismsOfAction") or {}).get("rows")) or []

    if not rows:
        return empty_df(extra_cols=["mechanism_of_action", "references"])

    recs: List[Dict[str, Any]] = []
    for r in rows:
        refs = sorted(
            {
                ref.get("source")
                for ref in (r.get("references") or [])
                if ref.get("source")
            }
        )
        ref_str = ", ".join(refs) if refs else None
        targets = r.get("targets") or []

        if not targets:
            recs.append(
                {
                    "gene_id": None,
                    "gene_name": r.get("targetName"),
                    "drug_id": drug_id,
                    "drug_name": drug_name,
                    "disease_id": None,
                    "disease_name": None,
                    "mechanism_of_action": r.get("mechanismOfAction"),
                    "references": ref_str,
                }
            )
            continue

        for t in targets:
            recs.append(
                {
                    "gene_id": t.get("id"),
                    "gene_name": t.get("approvedSymbol")
                    or t.get("approvedName")
                    or r.get("targetName"),
                    "drug_id": drug_id,
                    "drug_name": drug_name,
                    "disease_id": None,
                    "disease_name": None,
                    "mechanism_of_action": r.get("mechanismOfAction"),
                    "references": ref_str,
                }
            )

    return ensure_cols(
        pd.DataFrame.from_records(recs),
        extra_cols=["mechanism_of_action", "references"],
    )


async def get_drug_master(drug_name_or_id: str, *, how: str = "left") -> pd.DataFrame:
    """
    Combined: drug indications merged with mechanisms of action.
    Returns a full picture of what a drug treats and how it acts.
    """
    df_base, df_moa = await asyncio.gather(
        get_drug_indications(drug_name_or_id),
        get_drug_mechanisms(drug_name_or_id),
    )

    extra = ["phase", "status", "mechanism_of_action", "references"]

    if not df_moa.empty:
        moa_agg = df_moa.groupby(
            ["drug_id", "gene_id"], dropna=False, as_index=False
        ).agg(
            mechanism_of_action=(
                "mechanism_of_action",
                lambda x: "; ".join(sorted({v for v in x if v})),
            ),
            references=("references", lambda x: "; ".join(sorted({v for v in x if v}))),
            _moa_target_name=("gene_name", lambda x: next((v for v in x if v), None)),
        )
    else:
        moa_agg = pd.DataFrame(
            columns=[
                "drug_id",
                "gene_id",
                "mechanism_of_action",
                "references",
                "_moa_target_name",
            ]
        )

    if df_base.empty:
        return ensure_cols(df_moa.copy(), extra_cols=extra)

    has_target_ids = "gene_id" in df_base.columns and df_base["gene_id"].notna().any()

    if not has_target_ids and not moa_agg.empty:
        attach = moa_agg.copy()
        attach["gene_name"] = attach["_moa_target_name"]
        attach = attach.drop(columns=["_moa_target_name"])
        base_cols = [c for c in df_base.columns if c not in {"gene_id", "gene_name"}]
        df = df_base[base_cols].merge(attach, on="drug_id", how="left", validate="m:m")
        return ensure_cols(df, extra_cols=extra)

    df = df_base.merge(moa_agg, on=["drug_id", "gene_id"], how=how, validate="m:1")

    if "_moa_target_name" in df.columns:
        df["gene_name"] = df["gene_name"].fillna(df["_moa_target_name"])
        df.drop(columns=["_moa_target_name"], inplace=True)

    if "mechanism_of_action" not in df.columns:
        df["mechanism_of_action"] = None
    if "references" not in df.columns:
        df["references"] = None

    return ensure_cols(df, extra_cols=extra)


# ── NEW parsers ───────────────────────────────────────────────────────────────


def _parse_drug_profile(drug: Dict[str, Any]) -> pd.DataFrame:
    """
    Parse the basic drug profile into a single-row DataFrame.
    Covers: identity, adverse event summary, cross-references,
            child molecules, and parent molecule.
    """
    if not drug:
        return empty_df(
            extra_cols=[
                "description",
                "drug_type",
                "maximum_clinical_stage",
                "synonyms",
                "trade_names",
                "adverse_event_count",
                "adverse_event_critical_value",
                "cross_references",
                "child_molecule_ids",
                "parent_molecule_id",
            ]
        )

    ae = drug.get("adverseEvents") or {}
    ae_count = ae.get("count")
    ae_cv = ae.get("criticalValue")

    xrefs = (
        "; ".join(
            f"{x.get('source')}:{','.join(x.get('ids') or [])}"
            for x in (drug.get("crossReferences") or [])
            if x.get("source")
        )
        or None
    )

    child_ids = (
        ", ".join(
            c.get("id") for c in (drug.get("childMolecules") or []) if c.get("id")
        )
        or None
    )
    parent_id = (drug.get("parentMolecule") or {}).get("id")

    rec = {
        "drug_id": drug.get("id"),
        "drug_name": drug.get("name"),
        "description": drug.get("description"),
        "drug_type": drug.get("drugType"),
        "maximum_clinical_stage": drug.get("maximumClinicalStage"),
        "synonyms": ", ".join(drug.get("synonyms") or []) or None,
        "trade_names": ", ".join(drug.get("tradeNames") or []) or None,
        "adverse_event_count": ae_count,
        "adverse_event_critical_value": ae_cv,
        "cross_references": xrefs,
        "child_molecule_ids": child_ids,
        "parent_molecule_id": parent_id,
    }
    return pd.DataFrame([rec])


def _parse_drug_warnings(
    rows: List[Dict[str, Any]],
    drug_id: str,
    drug_name: str,
) -> pd.DataFrame:
    extra = [
        "warning_type",
        "description",
        "toxicity_class",
        "efo_warning_class",
        "efo_term",
        "country",
        "year",
        "references",
    ]
    if not rows:
        return empty_df(extra_cols=extra)

    recs = []
    for r in rows:
        refs = (
            "; ".join(
                f"{ref.get('source')}:{ref.get('url') or ''}"
                for ref in (r.get("references") or [])
                if ref.get("source")
            )
            or None
        )
        recs.append(
            {
                "drug_id": drug_id,
                "drug_name": drug_name,
                "warning_type": r.get("warningType"),
                "description": r.get("description"),
                "toxicity_class": r.get("toxicityClass"),
                "efo_warning_class": r.get("efoIdForWarningClass"),
                "efo_term": r.get("efoTerm"),
                "country": r.get("country"),
                "year": r.get("year"),
                "references": refs,
            }
        )
    return ensure_cols(pd.DataFrame.from_records(recs), extra_cols=extra)


def _parse_pharmacogenomics(
    rows: List[Dict[str, Any]],
    drug_id: str,
    drug_name: str,
) -> pd.DataFrame:
    extra = [
        "genotype_id",
        "genotype",
        "phenotype_text",
        "pgx_category",
        "evidence_level",
        "variant_rsid",
        "variant_functional_consequence",
        "is_direct_target",
        "literature",
    ]
    if not rows:
        return empty_df(extra_cols=extra)

    recs = []
    for r in rows:
        target = r.get("target") or {}
        recs.append(
            {
                "drug_id": drug_id,
                "drug_name": drug_name,
                "gene_name": target.get("approvedSymbol"),
                "genotype_id": r.get("genotypeId"),
                "genotype": r.get("genotype"),
                "phenotype_text": r.get("phenotypeText"),
                "pgx_category": r.get("pgxCategory"),
                "evidence_level": r.get("evidenceLevel"),
                "variant_rsid": r.get("variantRsId"),
                "variant_functional_consequence": (
                    (r.get("variantFunctionalConsequence") or {}).get("label")
                ),
                "is_direct_target": r.get("isDirectTarget"),
                "literature": ", ".join(r.get("literature") or []) or None,
            }
        )
    return ensure_cols(pd.DataFrame.from_records(recs), extra_cols=extra)


def _parse_adverse_events_full(
    ae_block: Dict[str, Any],
    drug_id: str,
    drug_name: str,
) -> pd.DataFrame:
    """Parse detailed adverseEvents rows (name, count, logLR, meddraCode)."""
    extra = ["ae_name", "ae_count", "log_lr", "meddra_code"]
    rows = (ae_block or {}).get("rows") or []
    if not rows:
        return empty_df(extra_cols=extra)

    recs = [
        {
            "drug_id": drug_id,
            "drug_name": drug_name,
            "ae_name": r.get("name"),
            "ae_count": r.get("count"),
            "log_lr": r.get("logLR"),
            "meddra_code": r.get("meddraCode"),
        }
        for r in rows
    ]
    return ensure_cols(pd.DataFrame.from_records(recs), extra_cols=extra)


# ── NEW fetch functions ───────────────────────────────────────────────────────


async def get_drug_synonyms(drug_name_or_id: str) -> pd.DataFrame:
    """Return only drug name, synonyms, and trade names."""
    drug_id, drug_name = await resolve_drug_id(drug_name_or_id)
    data = await _ot.run(DRUG_PROFILE_QUERY, {"chemblId": drug_id})
    drug = data.get("drug") or {}
    return pd.DataFrame(
        [
            {
                "drug_id": drug_id,
                "drug_name": drug_name,
                "synonyms": ", ".join(drug.get("synonyms") or []) or None,
                "trade_names": ", ".join(drug.get("tradeNames") or []) or None,
            }
        ]
    )


async def get_drug_profile(drug_name_or_id: str) -> pd.DataFrame:
    """
    Fetch basic drug profile: identity, adverse event summary,
    cross-references, child/parent molecules.
    """
    drug_id, _ = await resolve_drug_id(drug_name_or_id)
    data = await _ot.run(DRUG_PROFILE_QUERY, {"chemblId": drug_id})
    drug = data.get("drug") or {}
    return _parse_drug_profile(drug)


async def get_drug_warnings(drug_name_or_id: str) -> pd.DataFrame:
    """Fetch drug safety warnings (black-box, withdrawn, etc.)."""
    drug_id, drug_name = await resolve_drug_id(drug_name_or_id)
    data = await _ot.run(DRUG_FULL_QUERY, {"chemblId": drug_id})
    drug = data.get("drug") or {}
    rows = drug.get("drugWarnings") or []
    return _parse_drug_warnings(rows, drug_id, drug_name)


async def get_drug_pharmacogenomics(drug_name_or_id: str) -> pd.DataFrame:
    """Fetch pharmacogenomics data: genotype → phenotype relationships."""
    drug_id, drug_name = await resolve_drug_id(drug_name_or_id)
    data = await _ot.run(DRUG_FULL_QUERY, {"chemblId": drug_id})
    drug = data.get("drug") or {}
    rows = drug.get("pharmacogenomics") or []
    return _parse_pharmacogenomics(rows, drug_id, drug_name)


async def get_drug_adverse_events(drug_name_or_id: str) -> pd.DataFrame:
    """
    Fetch full adverse event rows (name, count, logLR, meddraCode).
    More detailed than the summary in get_drug_profile().
    """
    drug_id, drug_name = await resolve_drug_id(drug_name_or_id)
    data = await _ot.run(DRUG_FULL_QUERY, {"chemblId": drug_id})
    drug = data.get("drug") or {}
    ae_block = drug.get("adverseEvents") or {}
    return _parse_adverse_events_full(ae_block, drug_id, drug_name)


async def get_drug_full(
    drug_name_or_id: str,
) -> Dict[str, pd.DataFrame]:
    """
    Run all drug queries concurrently and return a dict of DataFrames:
      {
        'profile':          single-row identity/summary DataFrame,
        'indications':      disease indications,
        'mechanisms':       mechanisms of action,
        'warnings':         drug safety warnings,
        'pharmacogenomics': genotype-phenotype data,
        'adverse_events':   detailed adverse event rows,
      }
    """
    drug_id, drug_name = await resolve_drug_id(drug_name_or_id)

    profile_data, full_data, ind_data, moa_data = await asyncio.gather(
        _ot.run(DRUG_PROFILE_QUERY, {"chemblId": drug_id}),
        _ot.run(DRUG_FULL_QUERY, {"chemblId": drug_id}),
        _ot.run(DRUG_INDICATIONS_QUERY, {"chemblId": drug_id}),
        _ot.run(DRUG_MOA_QUERY, {"chemblId": drug_id}),
    )

    drug_full = full_data.get("drug") or {}
    drug_profile = profile_data.get("drug") or {}

    ind_rows = (
        ((ind_data.get("drug") or {}).get("indications") or {}).get("rows")
    ) or []
    moa_drug = moa_data.get("drug") or {}
    moa_rows = ((moa_drug.get("mechanismsOfAction") or {}).get("rows")) or []

    # Build mechanisms DataFrame inline (same logic as get_drug_mechanisms)
    moa_recs: List[Dict[str, Any]] = []
    for r in moa_rows:
        refs = sorted(
            {
                ref.get("source")
                for ref in (r.get("references") or [])
                if ref.get("source")
            }
        )
        ref_str = ", ".join(refs) if refs else None
        targets = r.get("targets") or []
        if not targets:
            moa_recs.append(
                {
                    "gene_id": None,
                    "gene_name": r.get("targetName"),
                    "drug_id": drug_id,
                    "drug_name": drug_name,
                    "disease_id": None,
                    "disease_name": None,
                    "mechanism_of_action": r.get("mechanismOfAction"),
                    "references": ref_str,
                }
            )
        else:
            for t in targets:
                moa_recs.append(
                    {
                        "gene_id": t.get("id"),
                        "gene_name": t.get("approvedSymbol")
                        or t.get("approvedName")
                        or r.get("targetName"),
                        "drug_id": drug_id,
                        "drug_name": drug_name,
                        "disease_id": None,
                        "disease_name": None,
                        "mechanism_of_action": r.get("mechanismOfAction"),
                        "references": ref_str,
                    }
                )
    df_mechanisms = ensure_cols(
        (
            pd.DataFrame.from_records(moa_recs)
            if moa_recs
            else empty_df(extra_cols=["mechanism_of_action", "references"])
        ),
        extra_cols=["mechanism_of_action", "references"],
    )

    return {
        "profile": _parse_drug_profile(drug_profile),
        "indications": _parse_drug_indications(ind_rows, drug_id, drug_name),
        "mechanisms": df_mechanisms,
        "warnings": _parse_drug_warnings(
            drug_full.get("drugWarnings") or [],
            drug_id,
            drug_name,
        ),
        "pharmacogenomics": _parse_pharmacogenomics(
            drug_full.get("pharmacogenomics") or [],
            drug_id,
            drug_name,
        ),
        "adverse_events": _parse_adverse_events_full(
            drug_full.get("adverseEvents") or {},
            drug_id,
            drug_name,
        ),
    }
