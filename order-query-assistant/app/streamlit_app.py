"""Streamlit chat UI for the NL-to-SQL order query assistant."""
import pandas as pd
import streamlit as st

from sql_agent import answer_question

st.set_page_config(page_title="Order Query Assistant", page_icon="📦")
st.title("📦 Order Query Assistant")
st.caption("Ask questions about orders, customers, and products in plain English.")

if "history" not in st.session_state:
    st.session_state.history = []

question = st.chat_input("e.g. How many orders are in progress?")

if question:
    with st.spinner("Thinking..."):
        result = answer_question(question)
    st.session_state.history.append(result)

for result in reversed(st.session_state.history):
    with st.chat_message("user"):
        st.write(result["question"])
    with st.chat_message("assistant"):
        st.write(result["answer"])
        with st.expander("Details (SQL & raw results)"):
            st.code(result["sql"], language="sql")
            if result["columns"] and result["rows"]:
                df = pd.DataFrame(result["rows"], columns=result["columns"])
                st.dataframe(df)
            elif not result.get("error"):
                st.write("No rows returned.")
