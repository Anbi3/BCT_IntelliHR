"""Run Member B's five grounded-answer checks against the local ChromaDB."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.member_b_rag import answer_question


PROJECT_ROOT = Path(__file__).resolve().parent.parent
QUESTIONS_PATH = PROJECT_ROOT / "evals" / "member_b_questions.json"
RESULTS_PATH = PROJECT_ROOT / "logs" / "member_b_eval_results.json"


def grade_answer(question: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    answer = result["answer"].casefold()
    sources = result["sources"]
    required = question["required_keywords"]
    matched = [keyword for keyword in required if keyword.casefold() in answer]
    if question["id"] == "B-05":
        passed = (
            not result["evidence_sufficient"]
            and "do not contain sufficient information" in answer
        )
    else:
        correct_source = any(
            item["source_filename"] == question["source"] for item in sources
        )
        passed = len(matched) >= max(1, (len(required) * 3 + 3) // 4) and correct_source
    return {
        "passed": passed,
        "matched_keywords": matched,
        "missing_keywords": [word for word in required if word not in matched],
        "source_found": any(
            item["source_filename"] == question["source"] for item in sources
        )
        if question["source"]
        else not result["evidence_sufficient"],
    }


def run_evaluation() -> dict[str, Any]:
    if not os.getenv("GEMINI_API_KEY", "").strip():
        raise RuntimeError(
            "Set GEMINI_API_KEY in .env before running the live evaluation."
        )
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    results = []
    for question in questions:
        response = answer_question(question["question"], log=False)
        grade = grade_answer(question, response)
        results.append(
            {
                "id": question["id"],
                "topic": question["topic"],
                "question": question["question"],
                "answer": response["answer"],
                "sources": [
                    {
                        "source_filename": item["source_filename"],
                        "section": item["section"],
                    }
                    for item in response["sources"]
                ],
                **grade,
            }
        )
        print(f"{question['id']}: {'PASS' if grade['passed'] else 'FAIL'}")

    passed = sum(result["passed"] for result in results)
    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "pass_rate": round(passed / len(results), 3) if results else 0.0,
        "results": results,
    }
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Member B evaluation: {passed}/{len(results)} passed")
    print(f"Results: {RESULTS_PATH}")
    return summary


if __name__ == "__main__":
    run_evaluation()
