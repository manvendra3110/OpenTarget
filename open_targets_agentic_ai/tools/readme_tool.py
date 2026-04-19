# tools/readme_tool.py


class ReadmeTool:
    """Capability and help tool for the agentic pipeline."""

    def get_capabilities(self) -> str:
        """Return a text guide describing supported tool types and query examples."""
        return """
# Open Targets Agentic AI Guide

## Tools

**Disease Tool** — Drugs & targets for diseases
  Returns: Drugs, targets, association scores, phases, synonyms, description
  Example: "Give list of breast cancer drugs"

**Drug Tool** — Indications & targets for drugs
  Returns: Diseases, targets, mechanisms, phases, synonyms, description
  Example: "What does aspirin treat?"

**Target Tool** — Diseases & drugs for genes/proteins
  Returns: Diseases, drugs, association scores, phases, pathways, synonyms
  Example: "Diseases associated with TP53"

## Entities Supported

**Diseases:** Medical names → EFO IDs (e.g., breast cancer → EFO_0000305)
**Drugs:** Generic/brand names → ChEMBL IDs (e.g., aspirin → CHEMBL25)
**Targets:** Gene symbols → Ensembl IDs (e.g., TP53 → ENSG00000141510)

## Query Patterns

**Single entity:** "Melanoma drugs", "What does metformin treat?"
**Cross-entity:** "Drugs that target TP53 in breast cancer treatment"
**Pathway:** "Pathways for EGFR"

## Resolution

Entity names are resolved via Open Targets mapIds and search API.
User text is mapped to standardized biomedical IDs automatically.

## Output

- Entity IDs with names
- Association scores where available
- Clinical trial phases and statuses
- Mechanisms of action for drugs
- Synonyms and descriptions from ontology

## Tips

Use specific names: "non-small cell lung carcinoma" > "lung cancer"
Use standard gene symbols: "EGFR", "TP53", "BRCA1"
Use generic drug names: "imatinib" > "Gleevec"
"""
