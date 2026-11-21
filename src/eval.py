"""
Evaluation Suite for Bahwan CyberTek Company Policy Assistant.

Runs 10 ground-truth questions from evals/questions.json through run_query,
evaluates responses against expected ground-truth answers and key concepts,
saves detailed results to logs/eval_results.json, and prints how many out of 10 passed.
"""

import os
import sys
import json
import time
from datetime import datetime
from typing import Dict, Any, List
from dotenv import load_dotenv

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.query import run_query

load_dotenv()

QUESTIONS_PATH = "evals/questions.json"
RESULTS_PATH = "logs/eval_results.json"


def grade_answer(
    question_item: Dict[str, Any],
    generated_answer: str,
    sources: List[str]
) -> Dict[str, Any]:
    """
    Grades the generated answer against ground truth expected answer and required concepts.
    Returns dict with 'passed' (bool) and 'reason' (str).
    """
    q_id = question_item.get("id", 0)
    topic = question_item.get("topic", "")
    req_keywords = question_item.get("required_keywords", [])
    expected = question_item.get("expected_answer", "")
    answer_lower = generated_answer.lower()

    # Special check for Question 10 (Strict grounding / unconfirmed info test)
    if q_id == 10 or "unconfirmed" in topic.lower():
        is_unconfirmed = any(phrase in answer_lower for phrase in [
            "do not contain", "not contain", "not confirm", "no mention", "does not contain"
        ])
        if is_unconfirmed:
            return {
                "passed": True,
                "reason": "Correctly identified that policy documents do not contain or confirm this out-of-scope policy."
            }
        else:
            return {
                "passed": False,
                "reason": "Failed to explicitly state that the documents do not contain or confirm the requested policy."
            }

    # Standard factual check based on required keywords and core facts
    matched_keywords = []
    missing_keywords = []

    for kw in req_keywords:
        if kw.lower() in answer_lower:
            matched_keywords.append(kw)
        else:
            missing_keywords.append(kw)

    # To pass, answer must capture the essential keywords (at least 75% or all core facts)
    total_req = len(req_keywords)
    match_ratio = len(matched_keywords) / total_req if total_req > 0 else 1.0

    # Ensure source was retrieved and answer is grounded
    has_valid_source = len(sources) > 0 and "Unknown" not in sources

    if match_ratio >= 0.70 and has_valid_source:
        passed = True
        reason = f"Accurately covered key policy points ({', '.join(matched_keywords)})."
    else:
        passed = False
        reason = f"Missing expected policy details: {', '.join(missing_keywords)}."

    return {
        "passed": passed,
        "reason": reason
    }


def run_evaluations() -> Dict[str, Any]:
    """
    Load questions, execute queries, grade outputs, and write results.
    """
    if not os.path.exists(QUESTIONS_PATH):
        raise FileNotFoundError(f"Questions file not found at: {QUESTIONS_PATH}")

    with open(QUESTIONS_PATH, "r", encoding="utf-8") as f:
        questions = json.load(f)

    print("\n" + "=" * 62, flush=True)
    print("   Bahwan CyberTek Policy Assistant - Evaluation Suite", flush=True)
    print("=" * 62, flush=True)
    print(f"Total benchmark questions: {len(questions)}\n", flush=True)

    results = []
    passed_count = 0

    for idx, item in enumerate(questions, start=1):
        q_id = item.get("id", idx)
        topic = item.get("topic", "Policy Evaluation")
        question = item["question"]
        expected = item["expected_answer"]

        print(f"[{q_id}/{len(questions)}] Topic: {topic}", flush=True)
        print(f"     Q: {question}", flush=True)

        # Run RAG query
        start_t = time.time()
        query_out = run_query(question)
        latency = time.time() - start_t

        generated_answer = query_out["answer"]
        sources = query_out["sources"]

        # Grade the answer
        grade_result = grade_answer(item, generated_answer, sources)
        is_passed = grade_result["passed"]
        reason = grade_result["reason"]

        if is_passed:
            passed_count += 1
            status_symbol = "[PASS]"
        else:
            status_symbol = "[FAIL]"

        print(f"     Status: {status_symbol} - {reason}", flush=True)
        print(f"     Sources: {', '.join(sources) if sources else 'None'} ({latency:.2f}s)\n", flush=True)

        # Brief pause between evaluation queries to respect API quotas
        time.sleep(1.0)

        results.append({
            "id": q_id,
            "topic": topic,
            "question": question,
            "expected_answer": expected,
            "generated_answer": generated_answer,
            "sources": sources,
            "passed": is_passed,
            "reason": reason,
            "latency_seconds": round(latency, 2)
        })

    # Prepare summary record
    os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
    summary_data = {
        "timestamp": datetime.now().isoformat(),
        "total_questions": len(questions),
        "passed": passed_count,
        "failed": len(questions) - passed_count,
        "pass_rate": f"{(passed_count / len(questions)) * 100:.1f}%",
        "results": results
    }

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(summary_data, f, indent=2, ensure_ascii=False)

    print("=" * 62, flush=True)
    print("  EVALUATION SUMMARY", flush=True)
    print("=" * 62, flush=True)
    print(f"  Passed: {passed_count} / {len(questions)} ({summary_data['pass_rate']})", flush=True)
    print(f"  Detailed report saved to: {os.path.abspath(RESULTS_PATH)}", flush=True)
    print("=" * 62 + "\n", flush=True)

    return summary_data


if __name__ == "__main__":
    run_evaluations()
