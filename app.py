from guardwrap import BudgetExceededException, get_metrics, reset_state, shield

SIMULATE_OPENAI_CRASH = False
LAST_PROMPT_SEEN_BY_LLM = ""


def llama_fallback(prompt: str) -> str:
    """Local/secondary fallback model triggered if OpenAI fails."""
    global LAST_PROMPT_SEEN_BY_LLM
    LAST_PROMPT_SEEN_BY_LLM = prompt
    return f"[Llama-3 Fallback] Processed sanitized prompt: {prompt}"


@shield(
    budget_usd=0.10,
    fallback=llama_fallback,
    cost_per_call=0.05,
    cache_threshold=0.85,
)
def call_openai(prompt: str) -> str:
    """Simulated OpenAI client protected by GuardWrap's @shield decorator."""
    global LAST_PROMPT_SEEN_BY_LLM
    if SIMULATE_OPENAI_CRASH:
        raise RuntimeError("Simulated OpenAI API 503 Service Unavailable")
    LAST_PROMPT_SEEN_BY_LLM = prompt
    return f"[OpenAI GPT-4o] Processed sanitized prompt: {prompt}"


if __name__ == "__main__":
    reset_state(clear_cache=True)
    print("=== GuardWrap Automated Verification Suite ===\n")

    # Test 1: Prompt with Email & Phone (PII Redaction + Cache Miss)
    prompt_1 = (
        "How do I reset my account password? "
        "Contact me at alice@example.com or 9876543210."
    )
    response_1 = call_openai(prompt_1)
    m = get_metrics()
    assert "alice@example.com" not in LAST_PROMPT_SEEN_BY_LLM
    assert "9876543210" not in LAST_PROMPT_SEEN_BY_LLM
    assert "[REDACTED_EMAIL]" in LAST_PROMPT_SEEN_BY_LLM
    assert "[REDACTED_PHONE]" in LAST_PROMPT_SEEN_BY_LLM
    assert m["pii_blocked"] == 2
    assert m["llm_calls"] == 1
    assert m["cache_hits"] == 0
    print(f"[PASS] Test 1 (PII Redaction + Cache Miss): {response_1}")

    # Test 2: Semantically similar prompt with different wording (Qdrant Cache Hit & $0 cost)
    prompt_2 = (
        "What steps do I follow to reset my account password? "
        "Reach me at bob@company.org or 9123456789."
    )
    response_2 = call_openai(prompt_2)
    m = get_metrics()
    assert response_2 == response_1
    assert m["cache_hits"] == 1
    assert m["llm_calls"] == 1
    assert round(float(m["spend_usd"]), 4) == 0.05
    assert round(float(m["money_saved_usd"]), 4) == 0.05
    print(f"[PASS] Test 2 (Semantic Cache Hit, $0 cost): {response_2}")

    # Test 3: Simulated OpenAI API crash (Automatic Llama Fallback)
    SIMULATE_OPENAI_CRASH = True
    prompt_3 = "Explain how zero-knowledge proofs work in simple terms."
    response_3 = call_openai(prompt_3)
    m = get_metrics()
    assert response_3.startswith("[Llama-3 Fallback]")
    assert m["fallbacks_used"] == 1
    assert m["llm_calls"] == 2
    assert round(float(m["spend_usd"]), 4) == 0.10
    print(f"[PASS] Test 3 (Automatic LLM Fallback): {response_3}")

    # Test 4: Exceeding budget_usd (Hard Kill Switch)
    prompt_4 = "Write a short haiku about distributed systems."
    try:
        call_openai(prompt_4)
        raise AssertionError("Expected BudgetExceededException was not raised!")
    except BudgetExceededException as exc:
        m = get_metrics()
        assert m["blocked_by_budget"] == 1
        print(f"[PASS] Test 4 (Hard Kill Switch): {exc}")

    print("\nAll 4 GuardWrap tests passed! Start the Next.js dashboard in ./web to inspect metrics.")
