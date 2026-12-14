import streamlit as st


def render_html(content):
    clean_html = "\n".join(
        line.strip()
        for line in content.splitlines()
        if line.strip()
    )

    st.markdown(
        clean_html,
        unsafe_allow_html=True
    )