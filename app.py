import streamlit as st
from main import agent_graph

st.set_page_config(page_title="SQL Assistant", page_icon="🗄️", layout="centered")
st.title("🗄️ Natural Language to SQL")

with st.form("query_form"):
    question = st.text_input("Ask a question about your database:", placeholder="e.g. How many customers are in each country?")
    submitted = st.form_submit_button("Run Query", type="primary")

if submitted:
    if not question.strip():
        st.warning("Please enter a question.")
    else:
        with st.spinner("Generating SQL and querying MySQL..."):
            result = agent_graph.invoke({"question": question.strip(), "retries": 0})

        sql = result.get("sql")
        error = result.get("error")
        rows = result.get("rows")

        if sql:
            st.subheader("Generated SQL")
            st.code(sql, language="sql")

        if error:
            st.error(f"Error: {error}")
        elif rows:
            st.subheader("Results")
            st.dataframe(rows, use_container_width=True)
        else:
            st.info("Query ran successfully, but returned no rows.")
