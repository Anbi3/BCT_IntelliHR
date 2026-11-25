from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from typing import Any

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.query import run_query  # noqa: E402

st.set_page_config(
    page_title="BCT IntelliHR — Policy Assistant",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

STARTER_PROMPTS: list[dict[str, str]] = [
    {
        "category": "Claims",
        "tag_class": "ihr-tag-claims",
        "question": "What are the pre-requisites for an associate to initiate a claim in the system?",
    },
    {
        "category": "Attendance Regularization",
        "tag_class": "ihr-tag-reg",
        "question": "What are the rules and hour limits for attendance regularization?",
    },
    {
        "category": "Timecard Rules",
        "tag_class": "ihr-tag-timecard",
        "question": (
            "What is the maximum limit for total normal hours entered on a timecard "
            "for India-based associates compared to non-India associates?"
        ),
    },
    {
        "category": "5-Day Work Week",
        "tag_class": "ihr-tag-workweek",
        "question": "What happens if an employee does not complete 40 hours in a 5-day work week?",
    },
]

POLICY_FILES: list[tuple[str, str]] = [
    ("Claims User Manual.docx", "Reimbursement prerequisites & approval flow"),
    ("Regularisiation User Manual.docx", "Attendance regularization rules & limits"),
    ("Timecard User Manual.docx", "Timecard hours, tasks & RMG escalation"),
    ("five_day_work_week.txt", "5-day work week schedule & payroll cut-off"),
]


def inject_custom_css() -> None:
    """Apply harmonious navy-indigo & sky-teal styling without disturbing native chat layout."""
    st.markdown(
        """
        <style>
        /* Refined spacing for main container */
        .block-container {
            padding-top: 1.75rem;
            padding-bottom: 2.5rem;
            max-width: 1080px;
        }

        /* ============================================================
           Left Sidebar: Deep Navy / Slate-Indigo Palette
           ============================================================ */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0f172a 0%, #162447 56%, #1b2d56 100%);
            border-right: 1px solid rgba(56, 189, 248, 0.24);
        }
        [data-testid="stSidebar"] > div:first-child {
            background: transparent;
        }
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] small,
        [data-testid="stSidebar"] summary {
            color: #e2e8f0;
        }
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
            color: #94a3b8;
        }
        [data-testid="stSidebar"] code {
            background: rgba(56, 189, 248, 0.16);
            color: #7dd3fc;
            border: 1px solid rgba(56, 189, 248, 0.28);
            padding: 0.08rem 0.35rem;
            border-radius: 5px;
        }
        [data-testid="stSidebar"] hr {
            border-color: rgba(148, 163, 184, 0.22);
            margin: 0.85rem 0;
        }
        [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button,
        [data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] svg {
            color: #cbd5e1;
            fill: currentColor;
        }

        /* Sidebar brand header card */
        .ihr-sidebar-brand {
            background: linear-gradient(
                135deg,
                rgba(56, 189, 248, 0.18) 0%,
                rgba(99, 102, 241, 0.16) 100%
            );
            border: 1px solid rgba(125, 211, 252, 0.30);
            border-radius: 12px;
            padding: 0.85rem 0.95rem;
            margin-bottom: 0.15rem;
        }
        .ihr-sidebar-eyebrow {
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #7dd3fc;
            margin-bottom: 0.22rem;
        }
        .ihr-sidebar-title {
            font-size: 1.24rem;
            font-weight: 700;
            color: #f8fafc;
            margin: 0 0 0.18rem 0;
            line-height: 1.2;
        }
        .ihr-sidebar-sub {
            font-size: 0.82rem;
            color: #cbd5e1;
            margin: 0;
        }

        /* Sidebar Indexed Chunks metric card */
        [data-testid="stSidebar"] [data-testid="stMetric"] {
            background: linear-gradient(
                135deg,
                rgba(14, 165, 233, 0.18) 0%,
                rgba(37, 99, 235, 0.22) 100%
            );
            border: 1px solid rgba(56, 189, 248, 0.42);
            border-left: 4px solid #38bdf8;
            border-radius: 12px;
            padding: 0.78rem 0.95rem;
            box-shadow: 0 4px 14px rgba(2, 6, 23, 0.22);
        }
        [data-testid="stSidebar"] [data-testid="stMetricLabel"] p {
            color: #bae6fd;
            font-size: 0.82rem;
            font-weight: 600;
            letter-spacing: 0.02em;
        }
        [data-testid="stSidebar"] [data-testid="stMetricValue"] {
            color: #ffffff;
            font-weight: 700;
        }

        /* Sidebar policy manuals expander */
        [data-testid="stSidebar"] [data-testid="stExpander"] {
            background: rgba(15, 23, 42, 0.48);
            border: 1px solid rgba(125, 211, 252, 0.24);
            border-radius: 10px;
            overflow: hidden;
        }
        [data-testid="stSidebar"] [data-testid="stExpander"] details summary {
            padding: 0.55rem 0.75rem;
        }
        [data-testid="stSidebar"] [data-testid="stExpander"] details summary:hover {
            background: rgba(56, 189, 248, 0.10);
        }
        [data-testid="stSidebar"] [data-testid="stExpander"] svg {
            color: #7dd3fc;
            fill: currentColor;
        }
        .ihr-doc-item {
            padding: 0.45rem 0.62rem;
            margin-bottom: 0.4rem;
            border-radius: 8px;
            border: 1px solid rgba(56, 189, 248, 0.22);
            background: rgba(30, 41, 59, 0.82);
        }
        .ihr-doc-name {
            font-size: 0.81rem;
            font-weight: 600;
            color: #f8fafc;
            display: block;
            margin-bottom: 0.1rem;
        }
        .ihr-doc-desc {
            font-size: 0.74rem;
            color: #cbd5e1;
            display: block;
            line-height: 1.35;
        }

        /* Sidebar top_k slider */
        [data-testid="stSidebar"] [data-testid="stSlider"] [data-testid="stWidgetLabel"] p {
            color: #e2e8f0;
            font-weight: 600;
        }
        [data-testid="stSidebar"] [data-testid="stSliderTickBarMin"],
        [data-testid="stSidebar"] [data-testid="stSliderTickBarMax"] {
            color: #94a3b8;
        }
        [data-testid="stSidebar"] [data-testid="stSliderThumbValue"] {
            color: #7dd3fc;
            font-weight: 700;
        }
        [data-testid="stSidebar"] [data-baseweb="slider"] [role="slider"] {
            background-color: #38bdf8;
            border: 2px solid #f0f9ff;
            box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.25);
        }

        /* Sidebar buttons: Clear chat & Export JSON */
        [data-testid="stSidebar"] .stButton > button {
            background: rgba(248, 113, 113, 0.14);
            border: 1px solid rgba(248, 113, 113, 0.44);
            color: #fee2e2;
            font-weight: 600;
            border-radius: 9px;
            transition: background 0.15s ease, border-color 0.15s ease, transform 0.12s ease;
        }
        [data-testid="stSidebar"] .stButton > button:hover:not(:disabled) {
            background: rgba(239, 68, 68, 0.28);
            border-color: #f87171;
            color: #ffffff;
        }
        [data-testid="stSidebar"] .stButton > button:disabled {
            background: rgba(30, 41, 59, 0.55);
            border-color: rgba(148, 163, 184, 0.24);
            color: #64748b;
            opacity: 0.7;
        }

        [data-testid="stSidebar"] .stDownloadButton > button {
            background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%);
            border: 1px solid rgba(125, 211, 252, 0.50);
            color: #ffffff;
            font-weight: 600;
            border-radius: 9px;
            transition: background 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
        }
        [data-testid="stSidebar"] .stDownloadButton > button:hover:not(:disabled) {
            background: linear-gradient(135deg, #0ea5e9 0%, #3b82f6 100%);
            border-color: #bae6fd;
            color: #ffffff;
            box-shadow: 0 3px 12px rgba(14, 165, 233, 0.35);
        }
        [data-testid="stSidebar"] .stDownloadButton > button:disabled {
            background: rgba(30, 41, 59, 0.55);
            border-color: rgba(148, 163, 184, 0.24);
            color: #64748b;
            opacity: 0.7;
        }

        /* ============================================================
           Main Canvas: Harmonized Navy-Indigo & Sky-Teal Accents
           ============================================================ */
        .ihr-hero {
            background: linear-gradient(
                135deg,
                rgba(15, 23, 42, 0.05) 0%,
                rgba(37, 99, 235, 0.11) 52%,
                rgba(14, 165, 233, 0.10) 100%
            );
            border: 1px solid rgba(37, 99, 235, 0.26);
            border-top: 3px solid #2563eb;
            border-radius: 14px;
            padding: 1.25rem 1.45rem;
            margin-bottom: 1.15rem;
        }
        .ihr-hero-badges {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            margin-bottom: 0.65rem;
        }
        .ihr-hero-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            font-size: 0.74rem;
            font-weight: 600;
            letter-spacing: 0.02em;
            padding: 0.22rem 0.66rem;
            border-radius: 999px;
            background: rgba(37, 99, 235, 0.12);
            border: 1px solid rgba(37, 99, 235, 0.30);
            color: var(--text-color);
        }
        .ihr-hero-badge-teal {
            background: rgba(13, 148, 136, 0.12);
            border-color: rgba(20, 184, 166, 0.35);
        }
        .ihr-hero-badge-sky {
            background: rgba(14, 165, 233, 0.12);
            border-color: rgba(56, 189, 248, 0.35);
        }
        .ihr-hero-title {
            margin: 0 0 0.32rem 0;
            font-size: 1.68rem;
            font-weight: 700;
            line-height: 1.25;
            color: var(--text-color);
        }
        .ihr-hero-subtitle {
            margin: 0;
            font-size: 0.95rem;
            line-height: 1.5;
            opacity: 0.86;
            color: var(--text-color);
        }

        /* Section caption */
        .ihr-section-label {
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            opacity: 0.75;
            margin: 0.35rem 0 0.65rem 0;
        }

        /* Starter prompt category tags */
        .ihr-prompt-tag {
            display: inline-block;
            font-size: 0.71rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            padding: 0.16rem 0.56rem;
            margin-bottom: 0.3rem;
            border-radius: 6px;
            background: rgba(14, 165, 233, 0.12);
            border: 1px solid rgba(14, 165, 233, 0.34);
            color: var(--text-color);
        }
        .ihr-tag-claims {
            background: rgba(37, 99, 235, 0.13);
            border-color: rgba(59, 130, 246, 0.38);
        }
        .ihr-tag-reg {
            background: rgba(13, 148, 136, 0.13);
            border-color: rgba(20, 184, 166, 0.38);
        }
        .ihr-tag-timecard {
            background: rgba(79, 70, 229, 0.13);
            border-color: rgba(129, 140, 248, 0.38);
        }
        .ihr-tag-workweek {
            background: rgba(2, 132, 199, 0.13);
            border-color: rgba(56, 189, 248, 0.38);
        }

        /* Starter prompt buttons in main area */
        [data-testid="stMainBlockContainer"] .stButton > button {
            text-align: left;
            justify-content: flex-start;
            border: 1px solid rgba(37, 99, 235, 0.25);
            border-left: 3px solid #2563eb;
            border-radius: 10px;
            padding: 0.65rem 0.85rem;
            line-height: 1.4;
            transition: border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
        }
        [data-testid="stMainBlockContainer"] .stButton > button:hover {
            border-color: #0ea5e9;
            border-left-color: #0ea5e9;
            background: rgba(14, 165, 233, 0.08);
            box-shadow: 0 2px 10px rgba(37, 99, 235, 0.10);
        }

        /* Source filename badges */
        .ihr-source-row {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.42rem;
            margin-top: 0.55rem;
            margin-bottom: 0.5rem;
        }
        .ihr-source-label {
            font-size: 0.77rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            opacity: 0.72;
            margin-right: 0.15rem;
        }
        .ihr-source-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            font-size: 0.78rem;
            font-weight: 600;
            padding: 0.2rem 0.64rem;
            border-radius: 999px;
            background: rgba(14, 165, 233, 0.11);
            border: 1px solid rgba(14, 165, 233, 0.34);
            color: var(--text-color);
        }

        /* Excerpt inspection cards */
        .ihr-chunk-card {
            background: var(--secondary-background-color);
            border: 1px solid rgba(37, 99, 235, 0.20);
            border-left: 3px solid #0284c7;
            border-radius: 10px;
            padding: 0.85rem 1rem;
            margin-bottom: 0.65rem;
        }
        .ihr-chunk-header {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.45rem;
            margin-bottom: 0.5rem;
            padding-bottom: 0.42rem;
            border-bottom: 1px solid rgba(148, 163, 184, 0.20);
        }
        .ihr-chunk-index {
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            padding: 0.14rem 0.52rem;
            border-radius: 6px;
            background: rgba(37, 99, 235, 0.12);
            border: 1px solid rgba(37, 99, 235, 0.26);
            color: var(--text-color);
        }
        .ihr-chunk-meta {
            display: flex;
            flex-wrap: wrap;
            gap: 0.35rem;
            align-items: center;
        }
        .ihr-chunk-id {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.73rem;
            padding: 0.16rem 0.48rem;
            border-radius: 6px;
            background: rgba(79, 70, 229, 0.11);
            border: 1px solid rgba(99, 102, 241, 0.24);
            color: var(--text-color);
            opacity: 0.9;
        }
        .ihr-chunk-body {
            font-size: 0.89rem;
            line-height: 1.56;
            white-space: pre-wrap;
            word-break: break-word;
            overflow-wrap: anywhere;
            color: var(--text-color);
            opacity: 0.93;
        }

        /* Friendly error callout */
        .ihr-error-box {
            background: rgba(239, 68, 68, 0.09);
            border: 1px solid rgba(239, 68, 68, 0.34);
            border-left: 4px solid #ef4444;
            border-radius: 10px;
            padding: 0.9rem 1.05rem;
            margin: 0.35rem 0 0.5rem 0;
        }
        .ihr-error-title {
            font-size: 0.95rem;
            font-weight: 700;
            margin: 0 0 0.3rem 0;
            color: var(--text-color);
        }
        .ihr-error-body {
            font-size: 0.9rem;
            line-height: 1.5;
            margin: 0 0 0.35rem 0;
            color: var(--text-color);
            opacity: 0.92;
        }
        .ihr-error-hint {
            font-size: 0.82rem;
            margin: 0;
            opacity: 0.8;
            color: var(--text-color);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=30, show_spinner=False)
def get_indexed_chunk_count() -> int | str:
    chroma_path = PROJECT_ROOT / "chroma_db"
    if not chroma_path.exists():
        return 0
    try:
        import chromadb

        client = chromadb.PersistentClient(path=str(chroma_path))
        col = client.get_collection("bct_policies")
        return col.count()
    except Exception:
        return "N/A"


def format_friendly_error(exc: Exception) -> tuple[str, str, str, str]:
    """Convert raw exceptions into a user-friendly callout tuple."""
    raw = str(exc).strip() or exc.__class__.__name__
    lowered = raw.lower()

    if "503" in lowered or "unavailable" in lowered or "overloaded" in lowered or "high demand" in lowered:
        return (
            "Gemini service temporarily busy (503 UNAVAILABLE)",
            "The upstream Gemini model is experiencing a brief traffic spike right now.",
            "Please wait a few seconds and submit your question again.",
            raw,
        )
    if "429" in lowered or "resource_exhausted" in lowered or "quota" in lowered or "rate limit" in lowered:
        return (
            "Gemini API rate limit reached (429)",
            "Too many requests were sent within a short window or the API quota was reached.",
            "Wait a moment before retrying, or verify your Gemini API quota.",
            raw,
        )
    if "gemini_api_key" in lowered:
        return (
            "Gemini API key missing",
            "GEMINI_API_KEY is not configured in the environment.",
            "Add a valid GEMINI_API_KEY entry to your .env file and reload the app.",
            raw,
        )
    if "collection" in lowered and ("not found" in lowered or "ingest.py" in lowered):
        return (
            "Policy knowledge base not indexed",
            "The ChromaDB collection 'bct_policies' could not be found.",
            "Run 'python src/ingest.py' in the project root, then refresh this page.",
            raw,
        )
    return (
        "Unable to complete policy query",
        "An unexpected error occurred while retrieving policies or generating the response.",
        "Try re-running the question or inspecting the technical details below.",
        raw,
    )


def render_error_callout(
    title: str,
    message: str,
    hint: str,
    detail: str | None = None,
) -> None:
    """Render a clean, readable error callout with optional collapsed details."""
    st.markdown(
        f"""
        <div class="ihr-error-box">
            <div class="ihr-error-title">⚠️ {html.escape(title)}</div>
            <p class="ihr-error-body">{html.escape(message)}</p>
            <p class="ihr-error-hint">{html.escape(hint)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if detail:
        with st.expander("Technical details", expanded=False):
            st.code(detail, language="text")


def render_sources_and_chunks(result: dict[str, Any]) -> None:
    """Render source filename pills and formatted retrieved policy excerpts."""
    sources = result.get("sources") or []
    chunks = result.get("retrieved_chunks") or []

    if sources:
        pills = "".join(
            f'<span class="ihr-source-pill">📄 {html.escape(str(src))}</span>'
            for src in sources
        )
        st.markdown(
            f'<div class="ihr-source-row"><span class="ihr-source-label">Sources</span>{pills}</div>',
            unsafe_allow_html=True,
        )

    if chunks:
        with st.expander(f"Retrieved policy excerpts ({len(chunks)})", expanded=False):
            for idx, item in enumerate(chunks, start=1):
                if isinstance(item, dict):
                    src_name = (
                        item.get("source")
                        or item.get("metadata", {}).get("source")
                        or "Unknown Source"
                    )
                    chunk_id = item.get("chunk_id") or item.get("id") or f"chunk_{idx}"
                    text = item.get("text") or item.get("document") or item.get("content") or str(item)
                else:
                    src_name = f"Excerpt {idx}"
                    chunk_id = f"chunk_{idx}"
                    text = str(item)

                cleaned_text = text.strip()
                st.markdown(
                    f"""
                    <div class="ihr-chunk-card">
                        <div class="ihr-chunk-header">
                            <span class="ihr-chunk-index">Excerpt #{idx}</span>
                            <div class="ihr-chunk-meta">
                                <span class="ihr-source-pill">📄 {html.escape(str(src_name))}</span>
                                <span class="ihr-chunk-id">{html.escape(str(chunk_id))}</span>
                            </div>
                        </div>
                        <div class="ihr-chunk-body">{html.escape(cleaned_text)}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_starter_prompts(compact: bool = False) -> None:
    """Render clickable sample HR policy questions covering all 4 policy areas."""
    key_prefix = "compact_sample" if compact else "starter_sample"
    cols = st.columns(2)
    for idx, item in enumerate(STARTER_PROMPTS):
        tag_cls = item.get("tag_class", "")
        with cols[idx % 2]:
            st.markdown(
                f'<span class="ihr-prompt-tag {html.escape(tag_cls)}">{html.escape(item["category"])}</span>',
                unsafe_allow_html=True,
            )
            if st.button(
                item["question"],
                key=f"{key_prefix}_{idx}",
                use_container_width=True,
            ):
                st.session_state.pending_prompt = item["question"]
                st.rerun()


def render_message(msg: dict[str, Any]) -> None:
    """Render a stored chat message (normal assistant response or formatted error)."""
    with st.chat_message(msg["role"]):
        if msg["role"] == "assistant" and msg.get("is_error"):
            render_error_callout(
                title=msg.get("error_title", "Unable to complete policy query"),
                message=msg.get("content", "An error occurred."),
                hint=msg.get("error_hint", "Please try again."),
                detail=msg.get("error_detail"),
            )
        else:
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                render_sources_and_chunks(msg)


if "messages" not in st.session_state:
    st.session_state.messages = []
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

inject_custom_css()
chunk_count = get_indexed_chunk_count()

with st.sidebar:
    st.markdown(
        """
        <div class="ihr-sidebar-brand">
            <div class="ihr-sidebar-eyebrow">Bahwan CyberTek</div>
            <div class="ihr-sidebar-title">📋 BCT IntelliHR</div>
            <p class="ihr-sidebar-sub">Grounded HR Policy Assistant</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()

    st.metric("Indexed policy chunks", chunk_count)

    with st.expander(f"Indexed Policy Manuals ({len(POLICY_FILES)})", expanded=False):
        for fname, desc in POLICY_FILES:
            st.markdown(
                f"""
                <div class="ihr-doc-item">
                    <span class="ihr-doc-name">📄 {html.escape(fname)}</span>
                    <span class="ihr-doc-desc">{html.escape(desc)}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.divider()
    top_k = st.slider(
        "Retrieved chunks (top_k)",
        min_value=1,
        max_value=12,
        value=8,
        help="Number of top semantic chunks retrieved from ChromaDB per question.",
    )

    st.divider()
    sidebar_actions_slot = st.empty()

    st.caption("All completed queries are logged to `logs/rag_logs.jsonl`.")

st.markdown(
    f"""
    <div class="ihr-hero">
        <div class="ihr-hero-badges">
            <span class="ihr-hero-badge">✦ Strictly Grounded RAG</span>
            <span class="ihr-hero-badge ihr-hero-badge-teal">📚 {len(POLICY_FILES)} Policy Manuals</span>
            <span class="ihr-hero-badge ihr-hero-badge-sky">🧩 {html.escape(str(chunk_count))} Indexed Chunks</span>
        </div>
        <h1 class="ihr-hero-title">Bahwan CyberTek HR Assistant</h1>
        <p class="ihr-hero-subtitle">
            Ask about reimbursement claims, attendance regularization, timecard hour rules, or the 5-day work week.
            Every response is grounded in indexed BCT policy documents with inspectable source excerpts.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

if not st.session_state.messages:
    st.markdown('<div class="ihr-section-label">Try a sample policy question</div>', unsafe_allow_html=True)
    render_starter_prompts(compact=False)
else:
    with st.expander("Quick sample questions", expanded=False):
        render_starter_prompts(compact=True)

for msg in st.session_state.messages:
    render_message(msg)

chat_input = st.chat_input("Ask a question about a BCT HR policy or procedure...")
prompt = st.session_state.pending_prompt or chat_input
if st.session_state.pending_prompt:
    st.session_state.pending_prompt = None

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            with st.status(
                f"Searching {chunk_count} policy chunks (top_k={top_k}) & generating grounded answer...",
                expanded=False,
            ) as status:
                result = run_query(prompt, top_k=top_k)
                sources = result.get("sources") or []
                chunks = result.get("retrieved_chunks") or []
                status.update(
                    label=(
                        f"Grounded answer ready • {len(chunks)} excerpts across "
                        f"{len(sources)} source{'s' if len(sources) != 1 else ''}"
                    ),
                    state="complete",
                    expanded=False,
                )

            answer = result.get("answer", "No answer returned.")
            st.markdown(answer)
            render_sources_and_chunks(result)

            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": answer,
                    "sources": sources,
                    "retrieved_chunks": chunks,
                }
            )
        except Exception as exc:
            title, friendly_msg, hint, detail = format_friendly_error(exc)
            if "status" in locals():
                status.update(label="Query could not be completed", state="error", expanded=False)
            render_error_callout(title=title, message=friendly_msg, hint=hint, detail=detail)
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": friendly_msg,
                    "is_error": True,
                    "error_title": title,
                    "error_hint": hint,
                    "error_detail": detail,
                    "sources": [],
                    "retrieved_chunks": [],
                }
            )

with sidebar_actions_slot.container():
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Clear chat", use_container_width=True, disabled=len(st.session_state.messages) == 0):
            st.session_state.messages = []
            st.session_state.pending_prompt = None
            st.rerun()
    with col2:
        transcript_json = json.dumps(st.session_state.messages, indent=2, ensure_ascii=False)
        st.download_button(
            label="Export JSON",
            data=transcript_json,
            file_name="intellihr_chat_session.json",
            mime="application/json",
            use_container_width=True,
            disabled=len(st.session_state.messages) == 0,
        )
