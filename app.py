"""Streamlit interface for Member B's grounded HR assistant."""

from __future__ import annotations

import io

import streamlit as st
from PIL import Image

from src.member_b_index import get_collection
from src.member_b_rag import answer_question, validate_screenshot


st.set_page_config(
    page_title="BCT IntelliHR",
    page_icon="💼",
    layout="wide",
)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "screenshot_uploader_version" not in st.session_state:
    st.session_state.screenshot_uploader_version = 0

with st.sidebar:
    st.title("BCT IntelliHR")
    st.caption("Grounded answers from official HR documents")
    st.subheader("Optional screenshot")
    st.caption(
        "Screenshots are processed in memory. If you choose analysis, the image "
        "is sent to Google Gemini and is not added to the index or interaction log."
    )
    uploaded_file = st.file_uploader(
        "Attach a PNG or JPEG",
        type=["png", "jpg", "jpeg"],
        key=f"screenshot_{st.session_state.screenshot_uploader_version}",
    )
    screenshot_bytes = uploaded_file.getvalue() if uploaded_file else None
    screenshot_consent = False

    if screenshot_bytes:
        try:
            validate_screenshot(screenshot_bytes)
            with Image.open(io.BytesIO(screenshot_bytes)) as image:
                st.image(image, caption="Temporary screenshot preview", use_container_width=True)
            screenshot_consent = st.checkbox(
                "I consent to send this screenshot to Google Gemini for analysis."
            )
        except (OSError, ValueError) as exc:
            st.error(f"Could not preview the uploaded image: {exc}")
            screenshot_bytes = None

        if st.button("Remove screenshot", use_container_width=True):
            st.session_state.screenshot_uploader_version += 1
            st.rerun()

    try:
        collection = get_collection()
        st.metric("Indexed HR passages", collection.count())
    except Exception as exc:
        st.error(f"Knowledge base status is unavailable: {exc}")

    if st.button("Clear chat history", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

st.title("Bahwan CyberTek HR Assistant")
st.write(
    "Ask about timecards or the 5-day work week announcement. "
    "Answers must be supported by retrieved official HR passages."
)


def render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    with st.expander(f"Official sources ({len(sources)})"):
        for source in sources:
            st.markdown(
                f"**{source['source_filename']} > {source['section']}**  \n"
                f"Distance: {source['distance']:.4f}"
            )
            st.text(source["text"])


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("screenshot_note"):
            st.caption(message["screenshot_note"])
        render_sources(message.get("sources", []))

question = st.chat_input("Ask a question about an HR procedure or policy")
if question:
    with st.chat_message("user"):
        st.markdown(question)
        if screenshot_bytes and screenshot_consent:
            st.caption("Screenshot included for this question.")
        elif screenshot_bytes:
            st.caption("Screenshot was not sent because consent was not given.")

    st.session_state.messages.append({"role": "user", "content": question})
    active_screenshot = (
        screenshot_bytes if screenshot_bytes and screenshot_consent else None
    )

    with st.chat_message("assistant"):
        with st.spinner("Searching official HR documents..."):
            try:
                result = answer_question(
                    question,
                    screenshot_bytes=active_screenshot,
                    allow_external_screenshot=bool(active_screenshot),
                )
                if not result["evidence_sufficient"]:
                    st.warning(result["answer"])
                else:
                    st.markdown(result["answer"])
                if result["screenshot_note"]:
                    st.caption(result["screenshot_note"])
                elif screenshot_bytes and screenshot_consent:
                    st.caption(
                        "Screenshot was not analyzed because GEMINI_API_KEY is not configured."
                    )
                render_sources(result["sources"])
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": result["answer"],
                        "sources": result["sources"],
                        "screenshot_note": result["screenshot_note"],
                    }
                )
            except Exception as exc:
                error = f"Unable to answer this question: {exc}"
                st.error(error)
                st.session_state.messages.append(
                    {"role": "assistant", "content": error, "sources": []}
                )
    if screenshot_bytes:
        st.session_state.screenshot_uploader_version += 1
        st.rerun()
