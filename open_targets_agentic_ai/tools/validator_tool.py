# tools/validator_tool.py


class ValidatorTool:
    def validate_answer(self, answer: str, evidence_items: list):
        report = {
            "has_evidence": len(evidence_items) > 0,
            "answer_length_ok": len(answer) > 50,
            "possible_hallucination": False,
            "notes": [],
        }

        if len(evidence_items) == 0:
            report["possible_hallucination"] = True
            report["notes"].append("No evidence retrieved.")

        if "I think" in answer:
            report["notes"].append("Contains uncertain language.")

        return report
