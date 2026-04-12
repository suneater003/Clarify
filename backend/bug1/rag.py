from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from typing import Any

from ingest import ensure_faiss_index
from utils import clean_text, parse_response
from multi_ai_fallback import multi_model_verify

SUPPORTED_LABELS = {"true", "mostly-true"}
REFUTED_LABELS = {"false", "pants-fire", "barely-true"}
UNCERTAIN_LABELS = {"half-true"}

PROMPT_TEMPLATE = """
You are a fact-checking assistant.

Use only the context to decide whether the question is supported, refuted, or uncertain.

Rules:
- If the context clearly supports the claim, return Supported.
- If the context clearly contradicts the claim, return Refuted.
- If the context is missing, weak, mixed, or unrelated, return Uncertain.
- If the claim is scientifically correct and the context supports it, mark Supported.
- If the context does not contain enough evidence, do not guess.

- If the claim is Refuted:
  - Clearly explain WHY it is false.
  - If possible, mention the origin of the misinformation (e.g., myths, outdated studies, social media rumors, misinterpretations).
  - Provide the correct factual explanation.

Return exactly one JSON object with this shape:
{{"status":"Supported|Refuted|Uncertain","confidence":0-100,"summary":"short explanation with reasoning and origin if refuted"}}

Context:
{context}

Question:
{question}
""".strip()


class QAChain:
    def __init__(self, retriever: Any, generator: Any | None) -> None:
        self.retriever = retriever
        self.generator = generator
        self.input_key = "question"

    def _compose_prompt(self, question: str, context: str) -> str:
        return PROMPT_TEMPLATE.format(question=question, context=context)

    def _generate_answer(self, prompt: str) -> str:
        if self.generator is None:
            return ""

        try:
            generated = self.generator(
                prompt,
                max_new_tokens=256,
                do_sample=False,
                temperature=0.0,
                return_full_text=False,
            )
        except Exception:
            return ""

        if isinstance(generated, list) and generated:
            first = generated[0]
            if isinstance(first, dict):
                return str(first.get("generated_text", "") or first.get("text", ""))
            return str(first)

        if isinstance(generated, dict):
            return str(generated.get("generated_text", "") or generated.get("text", ""))

        return str(generated)

    def invoke(self, inputs: dict[str, Any]) -> dict[str, Any]:
        question = clean_text(str(inputs.get(self.input_key, inputs.get("query", ""))))
        documents = self.retriever.get_relevant_documents(question)
        context = "\n\n".join(getattr(document, "page_content", "") for document in documents)

        if not context.strip():
            final_result = {
                "status": "Uncertain",
                "confidence": 20,
                "summary": "No relevant context was found in the knowledge base.",
            }
            return {"result": json.dumps(final_result), "source_documents": documents}

        prompt = self._compose_prompt(question, context)
        model_answer = self._generate_answer(prompt)

        final_result = _finalize_verdict(question, documents, model_answer)
        return {"result": json.dumps(final_result), "source_documents": documents}


def _build_generator() -> Any | None:
    # Keep generator optional by default for stability on environments
    # where local text-generation backends may crash.
    enable_generator = os.getenv("ENABLE_LOCAL_GENERATOR", "0").strip().lower()
    if enable_generator not in {"1", "true", "yes", "on"}:
        return None

    model_name = os.getenv("FACT_CHECK_MODEL", "TinyLlama/TinyLlama-1.1B-Chat-v1.0")
    try:
        from transformers import pipeline
    except ImportError:
        return None

    try:
        return pipeline(
            task="text-generation",
            model=model_name,
            max_new_tokens=256,
            do_sample=False,
            temperature=0.0,
            return_full_text=False,
        )
    except Exception:
        return None


@lru_cache(maxsize=1)
def get_qa_chain() -> QAChain:
    db = ensure_faiss_index()
    retriever = db.as_retriever(search_kwargs={"k": 4})
    return QAChain(retriever=retriever, generator=_build_generator())


def _context_relevance(question: str, documents: list[Any]) -> bool:
    if not documents:
        return False

    question_terms = {term for term in re.findall(r"[a-z0-9]+", question.lower()) if len(term) > 2}
    if not question_terms:
        return False

    context_text = " ".join(getattr(document, "page_content", "") for document in documents).lower()
    if not context_text.strip():
        return False

    overlap = sum(1 for term in question_terms if term in context_text)
    return overlap >= max(2, int(len(question_terms) * 0.2))


def _label_from_documents(documents: list[Any]) -> str:
    labels = []
    for document in documents:
        metadata = getattr(document, "metadata", {}) or {}
        label = str(metadata.get("label", "")).strip().lower()
        if label:
            labels.append(label)

    if any(label in SUPPORTED_LABELS for label in labels) and not any(label in REFUTED_LABELS for label in labels):
        return "Supported"
    if any(label in REFUTED_LABELS for label in labels) and not any(label in SUPPORTED_LABELS for label in labels):
        return "Refuted"
    if any(label in UNCERTAIN_LABELS for label in labels):
        return "Uncertain"
    return ""


def _normalize_relation_text(text: str) -> str:
    text = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    text = re.sub(r"\b(the|a|an)\b", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _extract_orbit_relation(text: str) -> tuple[str, str] | None:
    match = re.match(r"^(.*?)\s+orbits\s+(.*?)$", _normalize_relation_text(text))
    if not match:
        return None

    subject = match.group(1).strip()
    obj = match.group(2).strip()
    if not subject or not obj:
        return None

    return subject, obj


def _is_directional_contradiction(question: str, documents: list[Any]) -> bool:
    question_relation = _extract_orbit_relation(question)
    if not question_relation or not documents:
        return False

    context_text = getattr(documents[0], "page_content", "")
    context_relation = _extract_orbit_relation(context_text)
    if not context_relation:
        return False

    question_subject, question_object = question_relation
    context_subject, context_object = context_relation
    return question_subject == context_object and question_object == context_subject


def _make_summary(documents: list[Any], model_answer: str, status: str) -> str:
    if status == "Uncertain":
        return "No strong supporting context was found for the claim."

    if model_answer:
        parsed = parse_response(model_answer)
        summary = parsed.get("summary", "")
        if summary and summary != model_answer:
            return summary

    if status == "Supported":
        return "Retrieved evidence directly supports the claim."

    if status == "Refuted":
        return "Retrieved evidence directly contradicts the claim."

    context_snippet = " ".join(getattr(document, "page_content", "") for document in documents).strip()
    if context_snippet:
        return clean_text(context_snippet)[:160]

    return "The retrieved evidence supports the selected verdict."


def _finalize_verdict(question: str, documents: list[Any], model_answer: str) -> dict[str, Any]:
    if _is_directional_contradiction(question, documents):
        return {
            "status": "Refuted",
            "confidence": 90,
            "summary": "The retrieved evidence states the opposite relationship.",
        }

    if not _context_relevance(question, documents):
        return {
            "status": "Uncertain",
            "confidence": 20,
            "summary": "No relevant context was found in the knowledge base.",
        }

    model_parsed = parse_response(model_answer)
    label_verdict = _label_from_documents(documents)

    if label_verdict and model_parsed["status"] == "Uncertain":
        status = label_verdict
        confidence = 76 if status != "Uncertain" else 35
    elif label_verdict and model_parsed["status"] != label_verdict and label_verdict != "Uncertain":
        status = label_verdict
        confidence = max(model_parsed["confidence"], 72)
    else:
        status = model_parsed["status"]
        confidence = model_parsed["confidence"]

    if status == "Uncertain" and label_verdict in {"Supported", "Refuted"}:
        status = label_verdict
        confidence = 72

    return {
        "status": status,
        "confidence": max(0, min(100, int(confidence))),
        "summary": _make_summary(documents, model_answer, status),
    }


def verify_claim(text):
    try:
        qa_chain = get_qa_chain()   # ✅ THIS LINE FIXES EVERYTHING

        result = qa_chain.invoke({"question": text})
        answer = result.get("result", "")

        if not answer or "Uncertain" in answer or len(answer) < 20:
            print("[WARN] Switching to multi-model fallback...")
            return multi_model_verify(text)

        return answer

    except Exception as e:
        print("[ERROR] RAG failed:", e)
        return multi_model_verify(text)
