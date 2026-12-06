"""Minimal Streamlit landing page."""

import streamlit as st

from thingamajig.core import project_info


info = project_info()
st.set_page_config(page_title=info.name)
st.title(info.name)
st.write(f"Version: {info.version}")
st.write(info.status)
st.subheader("Initial research domains")
for domain in info.domains:
    st.markdown(f"- {domain}")
