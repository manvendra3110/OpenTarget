# agents/reasoning_agent.py

import json


REASONING_PROMPT = """You are a biomedical reasoning agent. Analyze the following evidence and provide chain-of-thought reasoning and insights.

Entity context:
- Disease: {disease_name}
- Drug: {drug_name}
- Target: {target_name}

Top Targets (by association score):
{targets_text}

Known Drugs:
{drugs_text}

Drug Profile:
{drug_profile_text}

Drug Synonyms & Trade Names:
{drug_synonyms_text}

Drug Safety Warnings:
{drug_warnings_text}

Pharmacogenomics:
{drug_pgx_text}

Adverse Events:
{drug_ae_text}

Phenotypes:
{phenotypes_text}

GWAS Evidence:
{gwas_text}

Target Safety Liabilities:
{target_safety_text}

Target Pharmacogenomics:
{target_pgx_text}

Credible Sets (molQTL):
{target_credible_sets_text}

DepMap Essentiality:
{target_depmap_text}

Gene Ontology:
{target_go_text}

Genetic Constraint:
{target_constraint_text}

Cancer Hallmarks:
{target_hallmarks_text}

Mouse Phenotypes:
{target_mouse_text}

Homologues:
{target_homologues_text}

Expression:
{target_expression_text}

Tractability:
{target_tractability_text}

Subcellular Locations:
{target_subcellular_text}

Relevant prior analyses (from memory):
{memory_text}

Provide your analysis as JSON with:
- "reasoning_trace": array of reasoning steps (strings)
- "insights": array of objects with "target", "association_score", "linked_drugs" (array), "priority_flag" ("high"/"medium"/"low"), "rationale" (string)

Return JSON only:"""


class ReasoningAgent:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    def integrate_evidence(self, evidence_items):
        integrated = {
            "disease": None,
            "drug": None,
            "target": None,
            "top_targets": [],
            "known_drugs": [],
            "drug_details": [],
            "target_associations": [],
            "pathways": [],
            "literature_summary": [],
            # New drug-related fields
            "drug_profile": [],
            "drug_synonyms": [],
            "drug_warnings": [],
            "drug_pharmacogenomics": [],
            "drug_adverse_events": [],
            # New disease-related fields
            "phenotypes": [],
            "gwas": [],
            # New target-related fields
            "target_safety": [],
            "target_pharmacogenomics": [],
            "target_credible_sets": [],
            "target_depmap": [],
            "target_gene_ontology": [],
            "target_constraint": [],
            "target_hallmarks": [],
            "target_mouse_phenotypes": [],
            "target_homologues": [],
            "target_expression": [],
            "target_tractability": [],
            "target_subcellular_locations": [],
        }

        for item in evidence_items:
            if "Disease match" in item.title:
                integrated["disease"] = item.content

            elif "Disease combined knowledge" in item.title:
                df = item.content
                if hasattr(df, "sort_values") and not df.empty:
                    # Extract target info
                    if "gene_id" in df.columns and "association_score" in df.columns:
                        target_df = df[df["gene_id"].notna()].drop_duplicates("gene_id")
                        if "association_score" in target_df.columns:
                            target_df = target_df.sort_values(
                                "association_score", ascending=False
                            )
                        integrated["top_targets"] = target_df.head(10).to_dict(
                            orient="records"
                        )
                    # Extract drug info
                    if "drug_id" in df.columns:
                        drug_df = df[df["drug_id"].notna()].drop_duplicates("drug_id")
                        integrated["known_drugs"] = drug_df.head(10).to_dict(
                            orient="records"
                        )

            elif "Drug match" in item.title:
                integrated["drug"] = item.content

            elif "Drug master data" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["drug_details"] = df.head(20).to_dict(orient="records")

            elif "Drug profile" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["drug_profile"] = df.to_dict(orient="records")

            elif "Synonyms" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["drug_synonyms"] = df.to_dict(orient="records")

            elif "Safety warnings" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["drug_warnings"] = df.head(20).to_dict(orient="records")

            elif "Pharmacogenomics" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    meta = item.metadata or {}
                    if meta.get("target_id"):
                        integrated["target_pharmacogenomics"] = df.head(20).to_dict(
                            orient="records"
                        )
                    else:
                        integrated["drug_pharmacogenomics"] = df.head(20).to_dict(
                            orient="records"
                        )

            elif "Adverse events" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["drug_adverse_events"] = df.head(20).to_dict(
                        orient="records"
                    )

            elif "Phenotype" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["phenotypes"] = df.head(20).to_dict(orient="records")

            elif "GWAS" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["gwas"] = df.head(20).to_dict(orient="records")

            elif "Target match" in item.title:
                integrated["target"] = item.content

            elif "Target associations" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_associations"] = df.head(20).to_dict(
                        orient="records"
                    )

            elif "Pathways" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["pathways"] = df.to_dict(orient="records")

            elif "Safety liabilities" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_safety"] = df.head(20).to_dict(orient="records")

            elif "Credible sets" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_credible_sets"] = df.head(20).to_dict(
                        orient="records"
                    )

            elif "DepMap essentiality" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_depmap"] = df.head(20).to_dict(orient="records")

            elif "Gene Ontology" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_gene_ontology"] = df.head(20).to_dict(
                        orient="records"
                    )

            elif "Genetic constraint" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_constraint"] = df.to_dict(orient="records")

            elif "Cancer hallmarks" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_hallmarks"] = df.head(20).to_dict(
                        orient="records"
                    )

            elif "Mouse phenotypes" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_mouse_phenotypes"] = df.head(20).to_dict(
                        orient="records"
                    )

            elif "Homologues" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_homologues"] = df.head(20).to_dict(
                        orient="records"
                    )

            elif "Expression data" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_expression"] = df.head(20).to_dict(
                        orient="records"
                    )

            elif "Tractability" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_tractability"] = df.to_dict(orient="records")

            elif "Subcellular locations" in item.title:
                df = item.content
                if hasattr(df, "to_dict") and not df.empty:
                    integrated["target_subcellular_locations"] = df.to_dict(
                        orient="records"
                    )

        return integrated

    def reason(self, integrated_context):
        if self.llm_client and self.llm_client.is_available():
            return self._reason_with_llm(integrated_context)
        return self._reason_rule_based(integrated_context)

    def _reason_with_llm(self, integrated_context):
        disease = integrated_context.get("disease", {})
        drug = integrated_context.get("drug", {})
        target = integrated_context.get("target", {})
        top_targets = integrated_context.get("top_targets", [])
        known_drugs = integrated_context.get("known_drugs", [])

        disease_name = (
            disease.get("name", "N/A") if isinstance(disease, dict) else "N/A"
        )
        drug_name = drug.get("name", "N/A") if isinstance(drug, dict) else "N/A"
        target_name = target.get("name", "N/A") if isinstance(target, dict) else "N/A"

        targets_text = (
            "\n".join(
                f"- {t.get('gene_name', t.get('symbol', 'N/A'))} (score={t.get('association_score', t.get('score', 'N/A'))})"
                for t in top_targets[:10]
            )
            or "None found"
        )

        drugs_text = (
            "\n".join(
                f"- {d.get('drug_name', 'N/A')} -> target: {d.get('gene_name', d.get('target_symbol', 'N/A'))}, phase: {d.get('phase', 'N/A')}"
                for d in known_drugs[:10]
            )
            or "None found"
        )

        drug_profile_text = self._format_records(
            integrated_context.get("drug_profile", []),
            ["drug_name", "drug_type", "maximum_clinical_stage", "description"],
        )
        drug_synonyms_text = self._format_records(
            integrated_context.get("drug_synonyms", []),
            ["drug_name", "synonyms", "trade_names"],
        )
        drug_warnings_text = self._format_records(
            integrated_context.get("drug_warnings", []),
            ["warning_type", "description", "toxicity_class", "country", "year"],
        )
        drug_pgx_text = self._format_records(
            integrated_context.get("drug_pharmacogenomics", []),
            [
                "gene_name",
                "genotype",
                "phenotype_text",
                "pgx_category",
                "evidence_level",
            ],
        )
        drug_ae_text = self._format_records(
            integrated_context.get("drug_adverse_events", []),
            ["ae_name", "ae_count", "log_lr", "meddra_code"],
        )
        phenotypes_text = self._format_records(
            integrated_context.get("phenotypes", []),
            ["phenotype_name", "phenotype_id", "qualifier"],
        )
        gwas_text = self._format_records(
            integrated_context.get("gwas", []),
            ["variant_id", "gene_name", "study_id", "pval"],
        )

        target_safety_text = self._format_records(
            integrated_context.get("target_safety", []),
            [
                "event",
                "datasource",
                "effect_direction",
                "effect_dosing",
                "tissue_label",
            ],
        )
        target_pgx_text = self._format_records(
            integrated_context.get("target_pharmacogenomics", []),
            [
                "genotype",
                "phenotype_text",
                "pgx_category",
                "evidence_level",
                "drug_from_source",
            ],
        )
        target_credible_sets_text = self._format_records(
            integrated_context.get("target_credible_sets", []),
            ["study_id", "variant_id", "beta", "confidence"],
        )
        target_depmap_text = self._format_records(
            integrated_context.get("target_depmap", []),
            ["tissue_name", "cell_line_name", "gene_effect", "disease_from_source"],
        )
        target_go_text = self._format_records(
            integrated_context.get("target_gene_ontology", []),
            ["go_id", "go_name", "aspect", "evidence"],
        )
        target_constraint_text = self._format_records(
            integrated_context.get("target_constraint", []),
            ["constraint_type", "score", "oe", "oe_lower", "oe_upper"],
        )
        target_hallmarks_text = self._format_records(
            integrated_context.get("target_hallmarks", []),
            ["hallmark_name", "description", "impact"],
        )
        target_mouse_text = self._format_records(
            integrated_context.get("target_mouse_phenotypes", []),
            ["phenotype_label", "phenotype_class_label", "allelic_composition"],
        )
        target_homologues_text = self._format_records(
            integrated_context.get("target_homologues", []),
            [
                "species_name",
                "homology_type",
                "target_gene_symbol",
                "query_pct_identity",
            ],
        )
        target_expression_text = self._format_records(
            integrated_context.get("target_expression", []),
            ["tissue_label", "rna_value", "rna_level", "protein_level", "organs"],
        )
        target_tractability_text = self._format_records(
            integrated_context.get("target_tractability", []),
            ["modality", "label", "value"],
        )
        target_subcellular_text = self._format_records(
            integrated_context.get("target_subcellular_locations", []),
            ["location", "source", "term_sl"],
        )

        memory_text = self._format_memory(integrated_context.get("memory_context", []))

        prompt = REASONING_PROMPT.format(
            disease_name=disease_name,
            drug_name=drug_name,
            target_name=target_name,
            targets_text=targets_text,
            drugs_text=drugs_text,
            drug_profile_text=drug_profile_text,
            drug_synonyms_text=drug_synonyms_text,
            drug_warnings_text=drug_warnings_text,
            drug_pgx_text=drug_pgx_text,
            drug_ae_text=drug_ae_text,
            phenotypes_text=phenotypes_text,
            gwas_text=gwas_text,
            target_safety_text=target_safety_text,
            target_pgx_text=target_pgx_text,
            target_credible_sets_text=target_credible_sets_text,
            target_depmap_text=target_depmap_text,
            target_go_text=target_go_text,
            target_constraint_text=target_constraint_text,
            target_hallmarks_text=target_hallmarks_text,
            target_mouse_text=target_mouse_text,
            target_homologues_text=target_homologues_text,
            target_expression_text=target_expression_text,
            target_tractability_text=target_tractability_text,
            target_subcellular_text=target_subcellular_text,
            memory_text=memory_text,
        )
        raw = self.llm_client.generate(prompt, temperature=0.2)

        try:
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start >= 0 and end > start:
                parsed = json.loads(raw[start:end])
                return {
                    "reasoning_trace": parsed.get("reasoning_trace", []),
                    "insights": parsed.get("insights", []),
                }
        except (json.JSONDecodeError, KeyError):
            pass

        return self._reason_rule_based(integrated_context)

    @staticmethod
    def _format_memory(memory_context):
        if not memory_context:
            return "No relevant prior analyses found."
        lines = []
        for mem in memory_context:
            query = mem.get("previous_query", "N/A")
            disease = mem.get("disease_name", "N/A")
            targets = (
                ", ".join(
                    f"{t['symbol']}(score={t['score']})"
                    for t in mem.get("top_targets", [])
                )
                or "none"
            )
            drugs = (
                ", ".join(
                    f"{d['drug_name']}->{d['target']}"
                    for d in mem.get("known_drugs", [])
                )
                or "none"
            )
            highlights = "; ".join(mem.get("reasoning_highlights", [])) or "none"
            lines.append(
                f"- Query='{query}', disease={disease}, targets=[{targets}], "
                f"drugs=[{drugs}], highlights=[{highlights}]"
            )
        return "\n".join(lines)

    @staticmethod
    def _format_records(records, fields):
        """Format a list of record dicts into readable text for prompts."""
        if not records:
            return "None found"
        lines = []
        for r in records[:10]:
            parts = [f"{f}={r.get(f, 'N/A')}" for f in fields]
            lines.append(f"- {', '.join(parts)}")
        return "\n".join(lines)

    def _reason_rule_based(self, integrated_context):
        reasoning_trace = []

        disease = integrated_context.get("disease")
        drug = integrated_context.get("drug")
        target = integrated_context.get("target")
        top_targets = integrated_context.get("top_targets", [])
        known_drugs = integrated_context.get("known_drugs", [])
        drug_details = integrated_context.get("drug_details", [])
        target_associations = integrated_context.get("target_associations", [])
        pathways = integrated_context.get("pathways", [])
        memory_context = integrated_context.get("memory_context", [])
        drug_profile = integrated_context.get("drug_profile", [])
        drug_synonyms = integrated_context.get("drug_synonyms", [])
        drug_warnings = integrated_context.get("drug_warnings", [])
        drug_pgx = integrated_context.get("drug_pharmacogenomics", [])
        drug_ae = integrated_context.get("drug_adverse_events", [])
        phenotypes = integrated_context.get("phenotypes", [])
        gwas = integrated_context.get("gwas", [])
        target_safety = integrated_context.get("target_safety", [])
        target_pgx = integrated_context.get("target_pharmacogenomics", [])
        target_credible_sets = integrated_context.get("target_credible_sets", [])
        target_depmap = integrated_context.get("target_depmap", [])
        target_go = integrated_context.get("target_gene_ontology", [])
        target_constraint = integrated_context.get("target_constraint", [])
        target_hallmarks = integrated_context.get("target_hallmarks", [])
        target_mouse = integrated_context.get("target_mouse_phenotypes", [])
        target_homologues = integrated_context.get("target_homologues", [])
        target_expression = integrated_context.get("target_expression", [])
        target_tractability = integrated_context.get("target_tractability", [])
        target_subcellular = integrated_context.get("target_subcellular_locations", [])

        if disease:
            reasoning_trace.append(
                f"Identified disease entity: {disease.get('name', 'unknown')}"
            )
        if drug:
            reasoning_trace.append(
                f"Identified drug entity: {drug.get('name', 'unknown')}"
            )
        if target:
            reasoning_trace.append(
                f"Identified target entity: {target.get('name', 'unknown')}"
            )

        if top_targets:
            reasoning_trace.append(
                f"Found {len(top_targets)} associated targets, ranked by association score."
            )
        if known_drugs:
            reasoning_trace.append(
                f"Found {len(known_drugs)} known drugs for the disease."
            )
        if drug_details:
            reasoning_trace.append(
                f"Found {len(drug_details)} drug indication/mechanism entries."
            )
        if drug_profile:
            reasoning_trace.append(
                f"Retrieved drug profile with type, clinical stage, and cross-references."
            )
        if drug_synonyms:
            syn_rec = drug_synonyms[0] if drug_synonyms else {}
            synonyms = syn_rec.get("synonyms", "none")
            trade = syn_rec.get("trade_names", "none")
            reasoning_trace.append(f"Drug synonyms: {synonyms}. Trade names: {trade}.")
        if drug_warnings:
            reasoning_trace.append(
                f"Found {len(drug_warnings)} safety warning(s) for this drug."
            )
        if drug_pgx:
            reasoning_trace.append(f"Found {len(drug_pgx)} pharmacogenomics record(s).")
        if drug_ae:
            reasoning_trace.append(f"Found {len(drug_ae)} adverse event(s) reported.")
        if phenotypes:
            reasoning_trace.append(
                f"Found {len(phenotypes)} phenotype(s) / clinical signs."
            )
        if gwas:
            reasoning_trace.append(f"Found {len(gwas)} GWAS variant(s) associated.")
        if target_associations:
            reasoning_trace.append(
                f"Found {len(target_associations)} target-drug-disease associations."
            )
        if pathways:
            reasoning_trace.append(f"Found {len(pathways)} pathways for the target.")
        if target_safety:
            reasoning_trace.append(
                f"Found {len(target_safety)} safety liability record(s) for the target."
            )
        if target_pgx:
            reasoning_trace.append(
                f"Found {len(target_pgx)} target-level pharmacogenomics record(s)."
            )
        if target_credible_sets:
            reasoning_trace.append(
                f"Found {len(target_credible_sets)} molQTL credible set(s)."
            )
        if target_depmap:
            reasoning_trace.append(
                f"Found {len(target_depmap)} DepMap essentiality score(s)."
            )
        if target_go:
            reasoning_trace.append(f"Found {len(target_go)} Gene Ontology term(s).")
        if target_constraint:
            reasoning_trace.append(
                f"Found {len(target_constraint)} genetic constraint score(s) (gnomAD)."
            )
        if target_hallmarks:
            reasoning_trace.append(f"Found {len(target_hallmarks)} cancer hallmark(s).")
        if target_mouse:
            reasoning_trace.append(
                f"Found {len(target_mouse)} mouse phenotype model(s)."
            )
        if target_homologues:
            reasoning_trace.append(
                f"Found {len(target_homologues)} homologue(s) across species."
            )
        if target_expression:
            reasoning_trace.append(
                f"Found {len(target_expression)} tissue expression record(s)."
            )
        if target_tractability:
            reasoning_trace.append(
                f"Found {len(target_tractability)} tractability assessment(s)."
            )
        if target_subcellular:
            reasoning_trace.append(
                f"Found {len(target_subcellular)} subcellular location(s)."
            )

        reasoning_trace.append(
            "Matched known drugs to disease-associated targets where possible."
        )

        if memory_context:
            prev_queries = [m.get("previous_query", "") for m in memory_context]
            reasoning_trace.append(
                f"Retrieved {len(memory_context)} relevant prior analysis(es): {prev_queries}. "
                "Cross-referencing previous findings with current evidence."
            )

        insights = []

        for t_rec in top_targets[:5]:
            symbol = t_rec.get("gene_name") or t_rec.get("symbol")
            score = t_rec.get("association_score") or t_rec.get("score")
            related_drugs = [
                d
                for d in known_drugs
                if d.get("gene_name") == symbol or d.get("target_symbol") == symbol
            ]

            insights.append(
                {
                    "target": symbol,
                    "association_score": score,
                    "linked_drugs": related_drugs,
                    "priority_flag": "high" if score and score > 0.5 else "medium",
                }
            )

        return {"reasoning_trace": reasoning_trace, "insights": insights}
