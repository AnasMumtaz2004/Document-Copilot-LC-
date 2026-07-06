import json
from groq import Groq
from rapidfuzz import fuzz


# ── job 1: resolve ambiguous pairs ──

def build_semantic_prompt(pairs, rule_contexts):
    """Build prompt for LLM call 1: resolve ambiguous pairs as match/mismatch."""
    lines = [
        "You are a trade finance document checker.",
        "For each pair below, determine if the two values mean the same",
        "thing despite being worded differently. Consider spelling,",
        "abbreviation, reordering, and formatting differences.",
        "Respond ONLY with a JSON object mapping each pair index to",
        "'match' or 'mismatch'.",
        "",
    ]
    for i, pair in enumerate(pairs):
        lines.append(f"Pair {i}:")
        lines.append(f"  Field: {pair['field']}")
        lines.append(f"  Value A ({pair['doc_a']}): \"{pair['val_a']}\"")
        lines.append(f"  Value B ({pair['doc_b']}): \"{pair['val_b']}\"")
        # only add the rule line if RAG found something for this index
        rule = rule_contexts[i] if rule_contexts and i < len(rule_contexts) else None
        if rule and rule.get("text"):
            lines.append(f"  Applicable rule: {rule['text']}")
        lines.append("")
    return "\n".join(lines)


def call_semantic_compare(pairs, rule_contexts, model, api_key):
    """One Groq call to resolve all ambiguous pairs. Returns dict of verdicts."""
    prompt = build_semantic_prompt(pairs, rule_contexts)
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    return json.loads(resp.choices[0].message.content)


def resolve_verdicts(pairs, verdicts):
    """Turn LLM verdicts into semantic_mismatch issues for mismatches."""
    issues = []
    for i, pair in enumerate(pairs):
        # anything that isn't a clean "match" gets flagged (conservative)
        verdict = str(verdicts.get(str(i), "mismatch")).strip().lower()
        if verdict != "match":
            issues.append({
                "doc_type": pair["doc_b"],
                "field": pair["field"],
                "kind": "semantic_mismatch",
                "message": f"{pair['field']} differs: '{pair['val_a']}' "
                           f"({pair['doc_a']}) vs '{pair['val_b']}' ({pair['doc_b']})",
                "citation": None,
                "severity": None,
            })
    return issues


def fallback_resolve(pairs):
    """Deterministic fallback if LLM call 1 failed. Tighter rapidfuzz at 75."""
    issues = []
    for pair in pairs:
        score = fuzz.token_sort_ratio(str(pair["val_a"]), str(pair["val_b"]))
        if score < 75:
            issues.append({
                "doc_type": pair["doc_b"],
                "field": pair["field"],
                "kind": "fuzzy_mismatch",
                "message": f"{pair['field']} fuzzy mismatch ({score:.1f}): "
                           f"'{pair['val_a']}' ({pair['doc_a']}) vs "
                           f"'{pair['val_b']}' ({pair['doc_b']})",
                "citation": None,
                "severity": "major",
            })
        else:
            issues.append({
                "doc_type": pair["doc_b"],
                "field": pair["field"],
                "kind": "needs_manual_review",
                "message": f"{pair['field']} could not be verified by LLM, "
                           f"needs human review: '{pair['val_a']}' "
                           f"({pair['doc_a']}) vs '{pair['val_b']}' ({pair['doc_b']})",
                "citation": None,
                "severity": "major",
            })
    return issues


# ── job 2: classify severity ──

def build_severity_prompt(issues):
    """Build prompt for LLM call 2: classify each issue as critical/major/minor."""
    lines = [
        "You are a trade finance compliance expert.",
        "For each discrepancy below, classify its severity:",
        "  critical — presentation will be refused, non-waivable",
        "  major — likely refusal, potentially waivable by applicant",
        "  minor — cosmetic difference, typically overlooked by banks",
        "Respond ONLY with a JSON object mapping each index to",
        "'critical', 'major', or 'minor'.",
        "",
    ]
    for i, issue in enumerate(issues):
        lines.append(f"Discrepancy {i}:")
        lines.append(f"  Field: {issue.get('field')}")
        lines.append(f"  Kind: {issue.get('kind')}")
        lines.append(f"  Message: {issue.get('message')}")
        # the citation gives the model the regulatory weight to judge severity
        if issue.get("citation"):
            lines.append(f"  Citation: {issue['citation']}")
        lines.append("")
    return "\n".join(lines)


def call_severity_classify(issues, model, api_key):
    """One Groq call to classify severity on all issues. Returns dict."""
    prompt = build_severity_prompt(issues)
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    return json.loads(resp.choices[0].message.content)


def apply_severity(issues, severities):
    """Stamp LLM severity onto each issue. Modifies issues in place."""
    for i, issue in enumerate(issues):
        # default to major if the model skipped an index or made up a label
        sev = str(severities.get(str(i), "major")).strip().lower()
        if sev not in ("critical", "major", "minor"):
            sev = "major"
        issue["severity"] = sev


def apply_default_severity(issues):
    """Fallback: map issue kind to severity deterministically."""
    critical = {"missing_doc", "lc_terms_incomplete", "lc_expired", "unreadable"}
    minor = {"missing_field", "date_invalid"}
    for issue in issues:
        if issue.get("severity"):
            continue
        kind = issue.get("kind")
        if kind in critical:
            issue["severity"] = "critical"
        elif kind in minor:
            issue["severity"] = "minor"
        else:
            issue["severity"] = "major"


# ── job 3: recommendation ──

def build_recommendation_prompt(issues):
    """Build prompt for LLM call 3: approve/reject with reasoning."""
    lines = [
        "You are a senior trade finance compliance officer reviewing",
        "a Letter of Credit document presentation.",
        "Below are all discrepancies found. Each has a severity, a UCP/ISBP",
        "citation, and a description.",
        "Based on these findings:",
        "1. Recommend 'approve' or 'reject'",
        "2. Write a summary (3-5 sentences) explaining your reasoning",
        "Guidelines:",
        "- Any critical discrepancy = reject (non-waivable)",
        "- Only major discrepancies = reject but note potentially waivable",
        "- Only minor discrepancies = approve with notes",
        "- No discrepancies = approve, clean presentation",
        "Respond ONLY with JSON:",
        "{'recommendation': 'approve' or 'reject', 'summary': 'your reasoning'}",
        "",
    ]
    if not issues:
        lines.append("No discrepancies were found.")
    else:
        for i, issue in enumerate(issues):
            lines.append(f"Discrepancy {i}:")
            lines.append(f"  Severity: {issue.get('severity')}")
            lines.append(f"  Field: {issue.get('field')}")
            lines.append(f"  Kind: {issue.get('kind')}")
            lines.append(f"  Message: {issue.get('message')}")
            if issue.get("citation"):
                lines.append(f"  Citation: {issue['citation']}")
            lines.append("")
    return "\n".join(lines)


def call_recommendation(issues, model, api_key):
    """One Groq call to get approve/reject with summary. Returns dict."""
    prompt = build_recommendation_prompt(issues)
    client = Groq(api_key=api_key)
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0,
    )
    return json.loads(resp.choices[0].message.content)


def default_recommendation(issues):
    """Fallback recommendation based on severity counts."""
    criticals = sum(1 for i in issues if i.get("severity") == "critical")
    majors = sum(1 for i in issues if i.get("severity") == "major")
    minors = sum(1 for i in issues if i.get("severity") == "minor")

    if criticals:
        return {
            "recommendation": "reject",
            "summary": f"Reject — {criticals} critical discrepancies found that are "
                       f"non-waivable under UCP 600. {majors} major and {minors} "
                       f"minor discrepancies also found.",
        }
    if majors:
        return {
            "recommendation": "reject",
            "summary": f"Reject — {majors} major discrepancies found that are likely "
                       f"grounds for refusal. They may be waivable by the applicant. "
                       f"{minors} minor discrepancies also found.",
        }
    if issues:
        return {
            "recommendation": "approve",
            "summary": f"Approve — {minors} minor discrepancies found. All are cosmetic "
                       f"or formatting differences typically overlooked by banks.",
        }
    return {
        "recommendation": "approve",
        "summary": "Approve — no discrepancies found. Clean presentation.",
    }


# ── shared: citations ──

def attach_citations(issues, query_fn=None):
    """Stamp UCP/ISBP article ref onto issues via RAG retrieval."""
    if query_fn is None:
        return issues

    for issue in issues:
        # don't overwrite a citation Agent 2 already stamped
        if issue.get("citation"):
            continue
        parts = []
        if issue.get("doc_type"):
            parts.append(issue["doc_type"])
        if issue.get("field"):
            parts.append(issue["field"])
        parts.append(issue.get("kind", ""))
        query_text = " ".join(parts)

        try:
            results = query_fn(query_text, k=1)
            if results:
                issue["citation"] = results[0].get("ref")
        except Exception:
            pass

    return issues
