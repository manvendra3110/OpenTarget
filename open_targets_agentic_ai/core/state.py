# core/state.py


class ToolRouter:
    def choose_tools(self, query: str):
        query_lower = query.lower()

        tools = []

        # Disease-related keywords
        if any(
            word in query_lower
            for word in [
                "disease",
                "arthritis",
                "cancer",
                "melanoma",
                "diabetes",
                "tumor",
                "syndrome",
                "disorder",
                "carcinoma",
                "leukemia",
                "phenotype",
                "symptom",
                "clinical sign",
                "gwas",
                "genome-wide",
                "variant",
                "snp",
                "genetic association",
                "hpo",
            ]
        ):
            tools.append("disease_tool")

        # Drug-related keywords
        if any(
            word in query_lower
            for word in [
                "drug",
                "treat",
                "therapy",
                "medication",
                "compound",
                "inhibitor",
                "mechanism",
                "indication",
            ]
        ):
            tools.append("drug_tool")

        # Target/gene-related keywords
        if any(
            word in query_lower
            for word in [
                "target",
                "gene",
                "protein",
                "pathway",
                "receptor",
                "kinase",
                "enzyme",
                "tp53",
                "egfr",
                "brca",
            ]
        ):
            tools.append("target_tool")

        # Default: use all three if nothing specific detected
        if not tools:
            tools.append("disease_tool")

        return tools
