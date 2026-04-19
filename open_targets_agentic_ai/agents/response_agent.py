# agents/response_agent.py


RESPONSE_PROMPT = """You are a biomedical research assistant. Based on the evidence below, write a clear, well-structured
summary answering the user's query. Include specific target names, drug names, association scores, and clinical phases.
When relevant prior analyses are available, reference them to provide continuity and highlight new or changed findings.

User query: {query}

Entity context:
- Disease: {disease_name}
- Drug: {drug_name}
- Target: {target_name}

Top Targets:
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

Key Insights:
{insights_text}

Relevant prior analyses (from memory):
{memory_text}

Write a comprehensive but concise research summary:"""


class ResponseAgent:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    def generate_response(
        self, user_query: str, integrated_context: dict, reasoning_output: dict
    ) -> str:
        if self.llm_client and self.llm_client.is_available():
            return self._generate_with_llm(
                user_query, integrated_context, reasoning_output
            )
        return self._generate_rule_based(
            user_query, integrated_context, reasoning_output
        )

    def _generate_with_llm(
        self, user_query: str, integrated_context: dict, reasoning_output: dict
    ) -> str:
        disease_info = integrated_context.get("disease", {})
        drug_info = integrated_context.get("drug", {})
        target_info = integrated_context.get("target", {})
        top_targets = integrated_context.get("top_targets", [])
        known_drugs = integrated_context.get("known_drugs", [])
        insights = reasoning_output.get("insights", [])

        disease_name = (
            disease_info.get("name", "N/A") if isinstance(disease_info, dict) else "N/A"
        )
        drug_name = (
            drug_info.get("name", "N/A") if isinstance(drug_info, dict) else "N/A"
        )
        target_name = (
            target_info.get("name", "N/A") if isinstance(target_info, dict) else "N/A"
        )

        targets_text = (
            "\n".join(
                f"- {t.get('gene_name', t.get('symbol', 'N/A'))}: score={t.get('association_score', t.get('score', 'N/A'))}"
                for t in top_targets[:10]
            )
            or "None found"
        )

        drugs_text = (
            "\n".join(
                f"- {d.get('drug_name', 'N/A')} -> target: {d.get('gene_name', d.get('target_symbol', 'N/A'))}, phase: {d.get('phase', 'N/A')}, status: {d.get('status', 'N/A')}"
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

        insights_text = (
            "\n".join(
                f"- {ins.get('target', 'N/A')}: priority={ins.get('priority_flag', 'N/A')}, "
                f"score={ins.get('association_score', 'N/A')}, "
                f"rationale={ins.get('rationale', 'N/A')}"
                for ins in insights[:5]
            )
            or "None"
        )

        memory_text = self._format_memory(integrated_context.get("memory_context", []))

        prompt = RESPONSE_PROMPT.format(
            query=user_query,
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
            insights_text=insights_text,
            memory_text=memory_text,
        )
        return self.llm_client.generate(prompt, temperature=0.3)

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
            lines.append(
                f"- Query='{query}', disease={disease}, targets=[{targets}], drugs=[{drugs}]"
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

    def _generate_rule_based(
        self, user_query: str, integrated_context: dict, reasoning_output: dict
    ) -> str:
        disease_info = integrated_context.get("disease", {})
        drug_info = integrated_context.get("drug", {})
        target_info = integrated_context.get("target", {})
        top_targets = integrated_context.get("top_targets", [])
        known_drugs = integrated_context.get("known_drugs", [])
        insights = reasoning_output.get("insights", [])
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

        disease_name = (
            disease_info.get("name") if isinstance(disease_info, dict) else None
        )
        drug_name = drug_info.get("name") if isinstance(drug_info, dict) else None
        target_name = target_info.get("name") if isinstance(target_info, dict) else None

        lines = []
        lines.append(f"User query: {user_query}")
        lines.append("")

        # Entity identification
        if disease_name:
            lines.append(f"Disease identified: {disease_name}")
        if drug_name:
            lines.append(f"Drug identified: {drug_name}")
        if target_name:
            lines.append(f"Target identified: {target_name}")
        if not disease_name and not drug_name and not target_name:
            lines.append("No specific entities could be resolved from the query.")
        lines.append("")

        # Drug profile
        if drug_profile:
            lines.append("Drug profile:")
            for p in drug_profile[:1]:
                lines.append(f"  Name: {p.get('drug_name', 'N/A')}")
                lines.append(f"  Type: {p.get('drug_type', 'N/A')}")
                lines.append(
                    f"  Max clinical stage: {p.get('maximum_clinical_stage', 'N/A')}"
                )
                desc = p.get("description", "")
                if desc:
                    lines.append(f"  Description: {desc[:200]}")
            lines.append("")

        # Synonyms & trade names
        if drug_synonyms:
            lines.append("Synonyms & trade names:")
            for s in drug_synonyms[:1]:
                if s.get("synonyms"):
                    lines.append(f"  Synonyms: {s['synonyms']}")
                if s.get("trade_names"):
                    lines.append(f"  Trade names: {s['trade_names']}")
            lines.append("")

        # Top targets
        if top_targets:
            lines.append("Top associated targets:")
            for i, t in enumerate(top_targets[:5], start=1):
                lines.append(
                    f"{i}. {t.get('gene_name', t.get('symbol', 'N/A'))} - association score: {t.get('association_score', t.get('score', 'N/A'))}"
                )
            lines.append("")

        # Known drugs
        if known_drugs:
            lines.append("Known drugs:")
            for i, d in enumerate(known_drugs[:5], start=1):
                lines.append(
                    f"{i}. {d.get('drug_name')} | target: {d.get('gene_name', d.get('target_symbol', 'N/A'))} | phase: {d.get('phase')} | status: {d.get('status')}"
                )
            lines.append("")

        # Drug warnings
        if drug_warnings:
            lines.append("Safety warnings:")
            for i, w in enumerate(drug_warnings[:5], start=1):
                lines.append(
                    f"{i}. {w.get('warning_type', 'N/A')}: {w.get('description', 'N/A')} "
                    f"(toxicity: {w.get('toxicity_class', 'N/A')}, country: {w.get('country', 'N/A')}, year: {w.get('year', 'N/A')})"
                )
            lines.append("")

        # Pharmacogenomics
        if drug_pgx:
            lines.append("Pharmacogenomics:")
            for i, p in enumerate(drug_pgx[:5], start=1):
                lines.append(
                    f"{i}. Gene: {p.get('gene_name', 'N/A')} | Genotype: {p.get('genotype', 'N/A')} | "
                    f"Phenotype: {p.get('phenotype_text', 'N/A')} | Category: {p.get('pgx_category', 'N/A')} | "
                    f"Evidence: {p.get('evidence_level', 'N/A')}"
                )
            lines.append("")

        # Adverse events
        if drug_ae:
            lines.append("Adverse events:")
            for i, ae in enumerate(drug_ae[:5], start=1):
                lines.append(
                    f"{i}. {ae.get('ae_name', 'N/A')} | count: {ae.get('ae_count', 'N/A')} | "
                    f"logLR: {ae.get('log_lr', 'N/A')} | MedDRA: {ae.get('meddra_code', 'N/A')}"
                )
            lines.append("")

        # Phenotypes
        if phenotypes:
            lines.append("Phenotypes / clinical signs:")
            for i, ph in enumerate(phenotypes[:5], start=1):
                lines.append(
                    f"{i}. {ph.get('phenotype_name', 'N/A')} ({ph.get('phenotype_id', 'N/A')})"
                )
            lines.append("")

        # GWAS
        if gwas:
            lines.append("GWAS evidence:")
            for i, g in enumerate(gwas[:5], start=1):
                lines.append(
                    f"{i}. Variant: {g.get('variant_id', 'N/A')} | Gene: {g.get('gene_name', 'N/A')} | "
                    f"Study: {g.get('study_id', 'N/A')} | p-value: {g.get('pval', 'N/A')}"
                )
            lines.append("")

        # Target safety liabilities
        if target_safety:
            lines.append("Target safety liabilities:")
            for i, s in enumerate(target_safety[:5], start=1):
                lines.append(
                    f"{i}. {s.get('event', 'N/A')} | source: {s.get('datasource', 'N/A')} | "
                    f"direction: {s.get('effect_direction', 'N/A')} | tissue: {s.get('tissue_label', 'N/A')}"
                )
            lines.append("")

        # Target pharmacogenomics
        if target_pgx:
            lines.append("Target pharmacogenomics:")
            for i, p in enumerate(target_pgx[:5], start=1):
                lines.append(
                    f"{i}. Genotype: {p.get('genotype', 'N/A')} | Phenotype: {p.get('phenotype_text', 'N/A')} | "
                    f"Category: {p.get('pgx_category', 'N/A')} | Drug: {p.get('drug_from_source', 'N/A')}"
                )
            lines.append("")

        # Credible sets
        if target_credible_sets:
            lines.append("Credible sets (molQTL):")
            for i, cs in enumerate(target_credible_sets[:5], start=1):
                lines.append(
                    f"{i}. Study: {cs.get('study_id', 'N/A')} | Variant: {cs.get('variant_id', 'N/A')} | "
                    f"Beta: {cs.get('beta', 'N/A')} | Confidence: {cs.get('confidence', 'N/A')}"
                )
            lines.append("")

        # DepMap essentiality
        if target_depmap:
            lines.append("DepMap essentiality:")
            for i, dm in enumerate(target_depmap[:5], start=1):
                lines.append(
                    f"{i}. Tissue: {dm.get('tissue_name', 'N/A')} | Cell line: {dm.get('cell_line_name', 'N/A')} | "
                    f"Gene effect: {dm.get('gene_effect', 'N/A')} | Disease: {dm.get('disease_from_source', 'N/A')}"
                )
            lines.append("")

        # Gene Ontology
        if target_go:
            lines.append("Gene Ontology:")
            for i, go in enumerate(target_go[:5], start=1):
                lines.append(
                    f"{i}. {go.get('go_name', 'N/A')} ({go.get('go_id', 'N/A')}) | "
                    f"Aspect: {go.get('aspect', 'N/A')} | Evidence: {go.get('evidence', 'N/A')}"
                )
            lines.append("")

        # Genetic constraint
        if target_constraint:
            lines.append("Genetic constraint (gnomAD):")
            for i, c in enumerate(target_constraint[:5], start=1):
                lines.append(
                    f"{i}. Type: {c.get('constraint_type', 'N/A')} | Score: {c.get('score', 'N/A')} | "
                    f"o/e: {c.get('oe', 'N/A')} ({c.get('oe_lower', 'N/A')}-{c.get('oe_upper', 'N/A')})"
                )
            lines.append("")

        # Cancer hallmarks
        if target_hallmarks:
            lines.append("Cancer hallmarks:")
            for i, h in enumerate(target_hallmarks[:5], start=1):
                lines.append(
                    f"{i}. {h.get('hallmark_name', 'N/A')} | Impact: {h.get('impact', 'N/A')} | "
                    f"{(h.get('description') or 'N/A')[:100]}"
                )
            lines.append("")

        # Mouse phenotypes
        if target_mouse:
            lines.append("Mouse phenotypes:")
            for i, m in enumerate(target_mouse[:5], start=1):
                lines.append(
                    f"{i}. {m.get('phenotype_label', 'N/A')} | Class: {m.get('phenotype_class_label', 'N/A')} | "
                    f"Allelic comp: {m.get('allelic_composition', 'N/A')}"
                )
            lines.append("")

        # Homologues
        if target_homologues:
            lines.append("Homologues:")
            for i, h in enumerate(target_homologues[:5], start=1):
                lines.append(
                    f"{i}. {h.get('species_name', 'N/A')} | Type: {h.get('homology_type', 'N/A')} | "
                    f"Gene: {h.get('target_gene_symbol', 'N/A')} | Identity: {h.get('query_pct_identity', 'N/A')}%"
                )
            lines.append("")

        # Expression
        if target_expression:
            lines.append("Expression:")
            for i, e in enumerate(target_expression[:5], start=1):
                lines.append(
                    f"{i}. Tissue: {e.get('tissue_label', 'N/A')} | RNA: {e.get('rna_level', 'N/A')} "
                    f"(value={e.get('rna_value', 'N/A')}) | Protein: {e.get('protein_level', 'N/A')}"
                )
            lines.append("")

        # Tractability
        if target_tractability:
            lines.append("Tractability:")
            for i, tr in enumerate(target_tractability[:5], start=1):
                lines.append(
                    f"{i}. Modality: {tr.get('modality', 'N/A')} | {tr.get('label', 'N/A')}: {tr.get('value', 'N/A')}"
                )
            lines.append("")

        # Subcellular locations
        if target_subcellular:
            lines.append("Subcellular locations:")
            for i, sc in enumerate(target_subcellular[:5], start=1):
                lines.append(
                    f"{i}. {sc.get('location', 'N/A')} | Source: {sc.get('source', 'N/A')}"
                )
            lines.append("")

        # Insights
        if insights:
            lines.append("Reasoned insights:")
            for item in insights[:5]:
                lines.append(
                    f"- Target {item['target']} appears {item['priority_flag']} priority with score {item['association_score']} and {len(item['linked_drugs'])} linked drugs."
                )
            lines.append("")

        if memory_context:
            lines.append("Context from prior analyses:")
            for mem in memory_context:
                prev_q = mem.get("previous_query", "N/A")
                prev_disease = mem.get("disease_name", "N/A")
                prev_targets = [
                    t.get("symbol", "?") for t in mem.get("top_targets", [])
                ]
                prev_drugs = [
                    d.get("drug_name", "?") for d in mem.get("known_drugs", [])
                ]
                lines.append(
                    f"  - Previous query: '{prev_q}' (disease: {prev_disease})"
                )
                if prev_targets:
                    lines.append(f"    Targets found: {', '.join(prev_targets)}")
                if prev_drugs:
                    lines.append(f"    Drugs found: {', '.join(prev_drugs)}")
                for h in mem.get("reasoning_highlights", []):
                    lines.append(f"    Insight: {h}")
            lines.append("")

        lines.append("Conclusion:")
        lines.append(
            "This answer integrates evidence from Open Targets including disease-target associations, drug data, "
            "pharmacogenomics, adverse events, safety warnings, gene ontology, expression, tractability, "
            "genetic constraint, cancer hallmarks, mouse phenotypes, and homologues where available."
        )

        return "\n".join(lines)
