"""Python & JS/TS LLM API token, model-tier, and prompt-caching waste analyzer."""

from __future__ import annotations

import re

from ..carbon import compute_impact
from ..diff_util import make_unified_diff
from ..models import FileInput, Finding

CODE_EXTS = (".py", ".js", ".ts", ".jsx", ".tsx", ".mjs")

# Expensive flagship model -> (recommended efficient model, cost reduction factor, monthly USD saved, monthly kWh saved)
FLAGSHIP_MODELS = {
    "gpt-4-turbo": ("gpt-4o-mini", "16x cheaper", 240.0, 145.0),
    "gpt-4-32k": ("gpt-4o-mini", "40x cheaper", 320.0, 190.0),
    "gpt-4o": ("gpt-4o-mini", "16x cheaper", 185.0, 115.0),
    "gpt-4": ("gpt-4o-mini", "30x cheaper", 290.0, 175.0),
    "claude-3-opus-20240229": ("claude-3-5-haiku-latest", "18x cheaper", 275.0, 165.0),
    "claude-3-opus": ("claude-3-5-haiku-latest", "18x cheaper", 275.0, 165.0),
    "claude-opus-4": ("claude-3-5-haiku-latest", "18x cheaper", 275.0, 165.0),
    "gemini-1.5-pro": ("gemini-2.5-flash", "8x cheaper", 140.0, 92.0),
    "o1-preview": ("gpt-4o-mini", "25x cheaper", 310.0, 185.0),
}

ROUTINE_HINTS = (
    "classify",
    "categorize",
    "summarize",
    "summary",
    "extract",
    "tag",
    "sentiment",
    "translate",
    "format",
    "json",
    "title",
    "moderate",
    "triage",
    "route",
    "intent",
)


def _is_code_file(path: str) -> bool:
    low = path.lower()
    return low.endswith(CODE_EXTS)


def _looks_like_llm_file(content: str) -> bool:
    markers = (
        "chat.completions.create",
        "responses.create",
        "messages.create",
        "generate_content",
        "generateContent",
        "openai",
        "anthropic",
        "genai",
        "gpt-4",
        "claude-3",
        "claude-opus",
    )
    low = content.lower()
    return any(m.lower() in low for m in markers)


def analyze_llm_tokens(files: list[FileInput]) -> list[Finding]:
    findings: list[Finding] = []
    for f in files:
        if not _is_code_file(f.path) or not _looks_like_llm_file(f.content):
            continue
        lines = f.content.splitlines()
        low_content = f.content.lower()

        # Rule LLM-001: Expensive flagship model used where mini/flash/haiku suffices
        for idx, line in enumerate(lines, start=1):
            m = re.search(r'model\s*[:=]\s*["\']([a-zA-Z0-9._-]+)["\']', line)
            if not m:
                continue
            model_name = m.group(1)
            if model_name in FLAGSHIP_MODELS:
                replacement, ratio_desc, usd_est, kwh_est = FLAGSHIP_MODELS[model_name]
                # Check if surrounding context looks like routine classification/extraction/summarization
                ctx_start = max(0, idx - 12)
                ctx_end = min(len(lines), idx + 15)
                ctx_text = "\n".join(lines[ctx_start:ctx_end]).lower()
                routine_hit = next((h for h in ROUTINE_HINTS if h in ctx_text), None)
                severity = "critical" if routine_hit else "high"
                if not routine_hit:
                    usd_est = round(usd_est * 0.65, 2)
                    kwh_est = round(kwh_est * 0.65, 2)

                new_line = line.replace(model_name, replacement, 1)
                patched_lines = list(lines)
                patched_lines[idx - 1] = new_line
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(usd_est, kwh_est)

                context_note = (
                    f"for routine `{routine_hit}` task" if routine_hit else "without model-tier routing"
                )
                findings.append(
                    Finding(
                        rule_id="LLM-001",
                        category="llm",
                        severity=severity,
                        title=f"Flagship model `{model_name}` used {context_note} ({ratio_desc} alternative available)",
                        file_path=f.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation=(
                            f"Route this call to `{replacement}` ({ratio_desc}, ~5–10x lower GPU inference energy "
                            "per token) and reserve flagship models for complex multi-step reasoning."
                        ),
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(f.path, f.content, patched_content),
                        patched_snippet=new_line.strip(),
                        assumptions="Assumes ~10M input + 2M output tokens/month at current API list pricing.",
                    )
                )
                break

        # Rule LLM-002: Missing max_tokens / max_output_tokens cap (unbounded runaway completions)
        call_re = re.compile(r"(chat\.completions\.create|messages\.create|responses\.create)\s*\(")
        for idx, line in enumerate(lines, start=1):
            if call_re.search(line):
                window = "\n".join(lines[idx - 1 : min(len(lines), idx + 14)])
                if not any(tok in window for tok in ("max_tokens", "max_completion_tokens", "max_output_tokens")):
                    is_js = f.path.lower().endswith((".js", ".ts", ".jsx", ".tsx", ".mjs"))
                    indent = re.match(r"^(\s*)", line).group(1) + "    "
                    add_line = f"{indent}max_tokens: 512," if is_js else f"{indent}max_tokens=512,"
                    patched_lines = list(lines)
                    patched_lines.insert(idx, add_line)
                    patched_content = "\n".join(patched_lines) + "\n"
                    usd, kwh, co2 = compute_impact(68.0, 42.0)

                    findings.append(
                        Finding(
                            rule_id="LLM-002",
                            category="llm",
                            severity="high",
                            title="Unbounded LLM generation without `max_tokens` cap",
                            file_path=f.path,
                            line=idx,
                            evidence=line.strip(),
                            recommendation=(
                                "Set an explicit `max_tokens` cap (e.g., 512) to prevent verbose/looping completions "
                                "that inflate output token spend (3–5x cost of input tokens) and GPU energy."
                            ),
                            monthly_usd_saved=usd,
                            monthly_kwh_saved=kwh,
                            monthly_co2_kg_saved=co2,
                            patch_diff=make_unified_diff(f.path, f.content, patched_content),
                            patched_snippet=add_line.strip(),
                            assumptions="Trims ~30% tail output token waste across production completions.",
                        )
                    )
                break

        # Rule LLM-003: Missing prompt caching on repeated system prompts
        has_system_prompt = ("system" in low_content) and (
            "system_prompt" in low_content or '"role": "system"' in low_content or "'role': 'system'" in low_content
        )
        has_caching = any(
            k in low_content for k in ("cache_control", "cached_content", "prompt_cache", "ephemeral", "lru_cache")
        )
        if has_system_prompt and not has_caching:
            sys_line = 1
            for idx, line in enumerate(lines, start=1):
                if "system" in line.lower():
                    sys_line = idx
                    break
            is_js = f.path.lower().endswith((".js", ".ts", ".jsx", ".tsx", ".mjs"))
            comment = (
                "// WasteZero: enable prompt caching (e.g. cache_control: { type: 'ephemeral' }) for static system prompts"
                if is_js
                else "# WasteZero: enable prompt caching (e.g. cache_control={'type': 'ephemeral'}) for static system prompts"
            )
            patched_lines = list(lines)
            patched_lines.insert(max(0, sys_line - 1), comment)
            patched_content = "\n".join(patched_lines) + "\n"
            usd, kwh, co2 = compute_impact(115.0, 74.0)

            findings.append(
                Finding(
                    rule_id="LLM-003",
                    category="llm",
                    severity="medium",
                    title="Repeated static system prompt sent without prompt caching (50–90% prefix waste)",
                    file_path=f.path,
                    line=sys_line,
                    evidence=lines[sys_line - 1].strip(),
                    recommendation=(
                        "Enable provider prompt caching (`cache_control: ephemeral` / Gemini Context Caching / "
                        "OpenAI prompt caching) to cut repeated prefix token cost & prefill compute by 50–90%."
                    ),
                    monthly_usd_saved=usd,
                    monthly_kwh_saved=kwh,
                    monthly_co2_kg_saved=co2,
                    patch_diff=make_unified_diff(f.path, f.content, patched_content),
                    patched_snippet=comment,
                    assumptions="Assumes 1,500-token static system prompt re-sent across 50k calls/month.",
                )
            )

        # Rule LLM-004: LLM API call directly inside a loop without batching/caching
        for idx, line in enumerate(lines, start=1):
            if re.match(r"^\s*(for|while)\b", line):
                body = "\n".join(lines[idx : min(len(lines), idx + 12)])
                if call_re.search(body) or "generate_content" in body:
                    is_js = f.path.lower().endswith((".js", ".ts", ".jsx", ".tsx", ".mjs"))
                    note = (
                        "// WasteZero: batch items into a single structured prompt or deduplicate with a cache before calling LLM"
                        if is_js
                        else "# WasteZero: batch items into a single structured prompt or deduplicate with a cache before calling LLM"
                    )
                    patched_lines = list(lines)
                    patched_lines.insert(idx - 1, note)
                    patched_content = "\n".join(patched_lines) + "\n"
                    usd, kwh, co2 = compute_impact(155.0, 98.0)

                    findings.append(
                        Finding(
                            rule_id="LLM-004",
                            category="llm",
                            severity="high",
                            title="Per-item LLM API call inside loop duplicates system prompt & overhead N times",
                            file_path=f.path,
                            line=idx,
                            evidence=line.strip(),
                            recommendation=(
                                "Batch 10–25 items per structured JSON LLM call and memoize identical inputs "
                                "to cut repeated prompt tokens and API latency by up to 80%."
                            ),
                            monthly_usd_saved=usd,
                            monthly_kwh_saved=kwh,
                            monthly_co2_kg_saved=co2,
                            patch_diff=make_unified_diff(f.path, f.content, patched_content),
                            patched_snippet=note,
                            assumptions="Eliminates N-1 redundant system-prompt prefill passes per batch job.",
                        )
                    )
                    break

    return findings
