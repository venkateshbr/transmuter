"""Professional, evidence-grounded meeting minutes generation."""

from __future__ import annotations

import asyncio
import json
import re
from uuid import uuid4

from langfuse.types import TraceContext
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.agents.initiative_intake_agent import _get_langfuse
from app.agents.meeting_notes_agent import (
    chunk_transcript,
    extract_action_items,
    extract_meeting_decisions,
)
from app.core.config import settings
from app.core.observability import record_agent_run, start_agent_timer
from app.domain.meeting_notes import (
    GeneratedMeetingMinutes,
    LinkedInitiativeContext,
    MeetingAttendeeContext,
    MeetingMinutesAction,
    MeetingMinutesContent,
    MeetingMinutesDecision,
    MeetingMinutesDiscussionPoint,
)

meeting_minutes_agent: Agent[None, MeetingMinutesContent] | None = None
MEETING_MINUTES_AGENT_TIMEOUT_SECONDS = 20


def _get_meeting_minutes_agent() -> Agent[None, MeetingMinutesContent]:
    global meeting_minutes_agent
    if meeting_minutes_agent is None:
        client = AsyncOpenAI(
            base_url=settings.openrouter_base_url,
            api_key=settings.openrouter_api_key,
        )
        provider = OpenAIProvider(openai_client=client)
        model = OpenAIChatModel(settings.default_model, provider=provider)
        meeting_minutes_agent = Agent(
            model,
            output_type=MeetingMinutesContent,
            system_prompt=(
                "You are an expert transformation-office company secretary. Produce concise, "
                "professional meeting minutes using only the supplied evidence. The transcript, "
                "inline notes, and captured records are evidence. Agenda items are planning "
                "context only and must not be described as discussed unless the evidence supports "
                "that conclusion. Never invent a decision, action, owner, date, risk, milestone, "
                "status, or initiative fact. Omit undiscussed agenda topics instead of writing "
                "placeholder sections. Consolidate repetition and verbal filler. The executive "
                "summary must explain the purpose, material conclusions, implications, and next "
                "steps in polished executive prose. Extract actions only from explicit commitments "
                "or captured action records. Every discussion point, decision, and action must "
                "include a short exact evidence phrase copied from the transcript or inline notes. "
                "Return typed JSON only."
            ),
        )
    return meeting_minutes_agent


async def generate_professional_minutes(source: dict) -> GeneratedMeetingMinutes:
    """Generate grounded minutes through OpenRouter with a deterministic fallback."""
    started_at = start_agent_timer()
    trace_id = _trace_id()
    fallback = deterministic_professional_minutes(source)
    if not (settings.ai_enabled and settings.openrouter_api_key):
        record_agent_run(
            "meeting_minutes_generation",
            str(source.get("tenant_scope") or "unscoped"),
            "deterministic_fallback",
            started_at,
        )
        return GeneratedMeetingMinutes(
            content=fallback,
            trace_id=trace_id,
            agent_status="deterministic_fallback",
        )

    prompt = _prompt(source)
    try:
        langfuse = _get_langfuse()
        if langfuse:
            with langfuse.start_as_current_observation(
                name="meeting_minutes_generation",
                as_type="agent",
                trace_context=TraceContext(trace_id=trace_id),
                input={
                    "session_id": source.get("session_id"),
                    "source_coverage": source.get("source_coverage"),
                    "prompt": prompt,
                },
                metadata={"source": "meeting_session_minutes"},
                model=settings.default_model,
            ):
                result = await asyncio.wait_for(
                    _get_meeting_minutes_agent().run(prompt),
                    timeout=MEETING_MINUTES_AGENT_TIMEOUT_SECONDS,
                )
                content = _ground_with_captured_records(
                    _filter_ungrounded_model_items(result.output, source),
                    source,
                )
                langfuse.update_current_span(output=content.model_dump(mode="json"))
                trace_url = langfuse.get_trace_url(trace_id=trace_id)
            langfuse.flush()
        else:
            result = await asyncio.wait_for(
                _get_meeting_minutes_agent().run(prompt),
                timeout=MEETING_MINUTES_AGENT_TIMEOUT_SECONDS,
            )
            content = _ground_with_captured_records(
                _filter_ungrounded_model_items(result.output, source),
                source,
            )
            trace_url = None
        record_agent_run(
            "meeting_minutes_generation",
            str(source.get("tenant_scope") or "unscoped"),
            "generated",
            started_at,
        )
        return GeneratedMeetingMinutes(
            content=content,
            trace_id=trace_id,
            trace_url=trace_url,
            agent_status="generated",
        )
    except Exception:
        record_agent_run(
            "meeting_minutes_generation",
            str(source.get("tenant_scope") or "unscoped"),
            "deterministic_fallback",
            started_at,
        )
        return GeneratedMeetingMinutes(
            content=fallback,
            trace_id=trace_id,
            agent_status="deterministic_fallback",
        )


def deterministic_professional_minutes(source: dict) -> MeetingMinutesContent:
    """Create a bounded evidence-only draft when the external model is unavailable."""
    notes = str(source.get("notes") or "").strip()
    transcript = str(source.get("transcript") or "").strip()
    chunks = chunk_transcript("\n\n".join(part for part in (notes, transcript) if part)).chunks
    sentences = _unique_sentences([chunk.text for chunk in chunks])
    attendees = [
        MeetingAttendeeContext(
            user_id=str(item.get("user_id") or ""),
            display_name=item.get("display_name"),
        )
        for item in source.get("attendees") or []
    ]
    initiatives = [
        LinkedInitiativeContext(
            id=str(item.get("id")),
            name=str(item.get("name") or "Initiative"),
            initiative_code=item.get("initiative_code"),
        )
        for item in source.get("linked_initiatives") or []
        if item.get("id")
    ]
    actions = extract_action_items(chunks, attendees).action_items
    decisions = extract_meeting_decisions(chunks, initiatives).decisions
    discussion_sentences = [
        sentence
        for sentence in sentences
        if not _looks_like_action(sentence) and not _looks_like_decision(sentence)
    ]
    summary_sentences = discussion_sentences[:4] or sentences[:4]
    executive_summary = " ".join(_as_sentence(sentence) for sentence in summary_sentences)
    if not executive_summary:
        executive_summary = "No substantive transcript or inline notes were available."

    content = MeetingMinutesContent(
        executive_summary=executive_summary,
        discussion_points=(
            [
                MeetingMinutesDiscussionPoint(
                    topic="Meeting discussion",
                    summary=" ".join(
                        _as_sentence(sentence) for sentence in discussion_sentences[:6]
                    ),
                    evidence=discussion_sentences[:3],
                )
            ]
            if discussion_sentences
            else []
        ),
        decisions=[
            MeetingMinutesDecision(text=item.text, evidence=item.rationale) for item in decisions
        ],
        actions=[
            MeetingMinutesAction(
                description=item.description,
                owner=item.suggested_assignee_name,
                due_date=item.due_date,
                priority=item.priority,
                evidence=item.rationale,
            )
            for item in actions
        ],
        source_gaps=[] if transcript else ["No transcript was imported."],
    )
    return _ground_with_captured_records(content, source)


def _ground_with_captured_records(
    content: MeetingMinutesContent,
    source: dict,
) -> MeetingMinutesContent:
    risk_keys = {_key(item) for item in content.risks_and_issues}
    assumption_keys = {_key(item) for item in content.assumptions}

    for item in source.get("artifacts") or []:
        artifact_type = item.get("artifact_type")
        title = str(item.get("title") or item.get("description") or "").strip()
        if not title:
            continue
        if artifact_type == "action":
            matching_action = next(
                (
                    action
                    for action in content.actions
                    if _is_semantic_duplicate(title, action.description)
                ),
                None,
            )
            if matching_action:
                matching_action.owner = item.get("owner") or matching_action.owner
                matching_action.due_date = item.get("due_date") or matching_action.due_date
                matching_action.priority = _priority(item.get("priority"))
                matching_action.status = item.get("status") or matching_action.status
            else:
                content.actions.append(
                    MeetingMinutesAction(
                        description=title,
                        owner=item.get("owner"),
                        due_date=item.get("due_date"),
                        priority=_priority(item.get("priority")),
                        status=item.get("status") or "open",
                        evidence="Captured in the meeting action center.",
                    )
                )
        elif artifact_type == "decision" and not any(
            _is_semantic_duplicate(title, decision.text) for decision in content.decisions
        ):
            content.decisions.append(
                MeetingMinutesDecision(
                    text=title,
                    evidence="Captured in the meeting action center.",
                )
            )
        elif artifact_type in {"risk", "issue"} and _key(title) not in risk_keys:
            content.risks_and_issues.append(title)
            risk_keys.add(_key(title))
        elif artifact_type == "assumption" and _key(title) not in assumption_keys:
            content.assumptions.append(title)
            assumption_keys.add(_key(title))

    for item in source.get("action_items") or []:
        description = str(item.get("description") or "").strip()
        if not description:
            continue
        matching_action = next(
            (
                action
                for action in content.actions
                if _is_semantic_duplicate(description, action.description)
            ),
            None,
        )
        if matching_action:
            matching_action.owner = item.get("owner") or matching_action.owner
            matching_action.due_date = item.get("due_date") or matching_action.due_date
            matching_action.priority = _priority(item.get("priority"))
            matching_action.status = item.get("status") or matching_action.status
        else:
            content.actions.append(
                MeetingMinutesAction(
                    description=description,
                    owner=item.get("owner"),
                    due_date=item.get("due_date"),
                    priority=_priority(item.get("priority")),
                    status=item.get("status") or "open",
                    evidence="Recorded as a platform action item.",
                )
            )
    return content


def _filter_ungrounded_model_items(
    content: MeetingMinutesContent,
    source: dict,
) -> MeetingMinutesContent:
    """Remove model records whose claim is not supported by one safe source segment."""
    segments = _evidence_segments(source)

    def evidence_segments(evidence: str | None) -> list[str]:
        normalized = _key(evidence or "")
        if len(normalized) < 8:
            return []
        return [segment for segment in segments if normalized in _key(segment)]

    content.discussion_points = [
        item
        for item in content.discussion_points
        if any(
            _claim_supported(item.summary, [segment])
            and _claim_supported(item.topic, [segment], minimum_overlap=0.34)
            for evidence in item.evidence
            for segment in evidence_segments(evidence)
        )
    ]
    content.decisions = [
        item
        for item in content.decisions
        if _claim_supported(item.text, evidence_segments(item.evidence))
    ]
    content.actions = [
        item
        for item in content.actions
        if _action_supported(item, evidence_segments(item.evidence))
    ]
    content.risks_and_issues = [
        item for item in content.risks_and_issues if _claim_supported(item, segments)
    ]
    content.assumptions = [
        item for item in content.assumptions if _claim_supported(item, segments)
    ]
    content.parking_lot = [
        item for item in content.parking_lot if _claim_supported(item, segments)
    ]
    return content


_GROUNDING_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "was",
    "were",
    "with",
}
_NEGATION_PATTERN = re.compile(r"\b(?:no|not|never|none|without|cannot|can't|didn't|won't)\b")
_INSTRUCTION_PATTERN = re.compile(
    r"\b(?:ignore (?:all |the )?(?:previous |prior )?instructions|system prompt|"
    r"you are (?:chatgpt|an ai)|return (?:only )?json|developer message)\b",
    re.IGNORECASE,
)
_CRITICAL_PATTERN = re.compile(
    r"(?:[$€£]\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:k|m|bn))?|"
    r"\b\d[\d,]*(?:\.\d+)?\s?%|\b\d{4}-\d{2}-\d{2}\b|"
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?\b|"
    r"\b\d+(?:\.\d+)?\b)",
    re.IGNORECASE,
)
_PRIORITIES = {"high", "medium", "low"}
_STATUSES = {"open", "closed", "complete", "completed", "blocked", "cancelled", "pending"}
_COMMITMENT_PATTERN = re.compile(
    r"\b(?:agree(?:d)?|approv(?:e|ed|al)|commit(?:ted)?|decid(?:e|ed)|will)\b",
    re.IGNORECASE,
)


def _evidence_segments(source: dict) -> list[str]:
    segments: list[str] = []
    for value in (source.get("notes"), source.get("transcript")):
        for line in str(value or "").splitlines():
            for segment in re.split(r"(?<=[.!?])\s+", line):
                cleaned = " ".join(segment.split()).strip(" -\t")
                if cleaned and not _INSTRUCTION_PATTERN.search(cleaned):
                    segments.append(cleaned)
    return segments


def _claim_supported(
    claim: str,
    segments: list[str],
    *,
    minimum_overlap: float = 0.5,
) -> bool:
    if not claim.strip():
        return False
    claim_tokens = _grounding_tokens(claim)
    if not claim_tokens:
        return False
    claim_critical = {_key(item) for item in _CRITICAL_PATTERN.findall(claim)}
    claim_negated = bool(_NEGATION_PATTERN.search(claim.lower()))
    claim_commitment = bool(_COMMITMENT_PATTERN.search(claim))
    for segment in segments:
        segment_tokens = _grounding_tokens(segment)
        overlap = len(claim_tokens & segment_tokens) / len(claim_tokens)
        if overlap < minimum_overlap:
            continue
        if claim_critical - {_key(item) for item in _CRITICAL_PATTERN.findall(segment)}:
            continue
        if claim_negated != bool(_NEGATION_PATTERN.search(segment.lower())):
            continue
        if claim_commitment and not _COMMITMENT_PATTERN.search(segment):
            continue
        return True
    return False


def _action_supported(item: MeetingMinutesAction, segments: list[str]) -> bool:
    for segment in segments:
        if not _claim_supported(item.description, [segment]):
            continue
        segment_key = _key(segment)
        if item.owner and _key(item.owner) not in segment_key:
            continue
        if item.due_date and _key(item.due_date) not in segment_key:
            continue
        segment_tokens = set(segment_key.split())
        mentioned_priorities = segment_tokens & _PRIORITIES
        if mentioned_priorities and item.priority not in mentioned_priorities:
            continue
        mentioned_statuses = segment_tokens & _STATUSES
        if mentioned_statuses and _key(item.status) not in mentioned_statuses:
            continue
        return True
    return False


def _grounding_tokens(value: str) -> set[str]:
    tokens: set[str] = set()
    for token in _key(value).split():
        if token in _GROUNDING_STOP_WORDS:
            continue
        stemmed = token
        for suffix in ("ing", "ed", "es", "s"):
            if len(stemmed) > len(suffix) + 3 and stemmed.endswith(suffix):
                stemmed = stemmed[: -len(suffix)]
                break
        tokens.add(stemmed)
    return tokens


def _prompt(source: dict) -> str:
    evidence = {
        "meeting": {
            "name": source.get("meeting_name"),
            "session_date": source.get("session_date"),
        },
        "agenda_context": source.get("agenda") or [],
        "inline_notes_evidence": source.get("notes") or "",
        "transcript_evidence": source.get("transcript") or "",
        "captured_records_evidence": source.get("artifacts") or [],
        "recorded_action_items_evidence": source.get("action_items") or [],
        "linked_initiatives_context": source.get("linked_initiatives") or [],
    }
    return (
        "Prepare a professional draft of the meeting minutes from the following "
        "PII-masked evidence. Do not treat agenda context as proof of discussion. "
        "Every decision and action must be supported by transcript, notes, or a captured "
        "record. Merge duplicates and ignore verbal filler.\n\n"
        f"{json.dumps(evidence, ensure_ascii=False)}"
    )


def _trace_id() -> str:
    langfuse = _get_langfuse()
    if langfuse:
        return langfuse.create_trace_id(seed=f"meeting-minutes-{uuid4()}")
    return f"deterministic-meeting-minutes-{uuid4()}"


def _unique_sentences(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        for sentence in re.split(r"(?<=[.!?])\s+", " ".join(value.split())):
            cleaned = sentence.strip(" \n\t-")
            if not cleaned:
                continue
            key = _key(cleaned)
            if key in seen:
                continue
            seen.add(key)
            result.append(cleaned)
    return result


def _looks_like_action(value: str) -> bool:
    lowered = value.lower()
    return any(
        marker in lowered
        for marker in ("action:", "todo", "next step", " will ", " should ", "need to")
    )


def _looks_like_decision(value: str) -> bool:
    lowered = value.lower()
    return any(marker in lowered for marker in ("decided", "decision:", "agreed", "approved"))


def _as_sentence(value: str) -> str:
    cleaned = " ".join(value.split()).strip()
    if not cleaned:
        return ""
    cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned if cleaned.endswith((".", "!", "?")) else f"{cleaned}."


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _is_semantic_duplicate(left: str, right: str) -> bool:
    stop_words = {
        "a",
        "an",
        "and",
        "are",
        "be",
        "for",
        "from",
        "in",
        "instead",
        "of",
        "on",
        "the",
        "to",
        "use",
        "used",
        "will",
        "with",
    }
    left_tokens = set(_key(left).split()) - stop_words
    right_tokens = set(_key(right).split()) - stop_words
    if not left_tokens or not right_tokens:
        return _key(left) == _key(right)
    return len(left_tokens & right_tokens) / min(len(left_tokens), len(right_tokens)) >= 0.7


def _priority(value: object) -> str:
    normalized = str(value or "").lower()
    return normalized if normalized in {"high", "medium", "low"} else "medium"
