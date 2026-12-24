import streamlit as st
from auth import authenticate_user
from main import agent_graph

st.set_page_config(page_title="SQL Assistant", page_icon="🗄️", layout="wide")

st.markdown(
    """
    <style>
    .stApp {
        background-color: #faf9f6;
        color: #1e293b;
    }
    [data-testid="stSidebar"] {
        background-color: #f1f5f9;
        border-right: 1px solid #e2e8f0;
    }
    [data-testid="stForm"] {
        background-color: #ffffff;
        padding: 1.25rem;
        border-radius: 12px;
        border: 1px solid #e2e8f0;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    }
    .role-badge {
        display: inline-block;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        background-color: #eef2ff;
        color: #4f46e5;
        border: 1px solid #c7d2fe;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .perm-card {
        background-color: #ffffff;
        padding: 0.75rem 0.9rem;
        border-radius: 8px;
        border: 1px solid #e2e8f0;
        font-size: 0.85rem;
        color: #475569;
    }
    .stButton > button[kind="primary"],
    .stFormSubmitButton > button[kind="primary"] {
        background-color: #4f46e5;
        border: none;
        color: #ffffff;
        border-radius: 8px;
        font-weight: 600;
    }
    .stButton > button[kind="primary"]:hover,
    .stFormSubmitButton > button[kind="primary"]:hover {
        background-color: #4338ca;
    }
    .stButton > button {
        border-radius: 8px;
        border: 1px solid #cbd5e1;
        background-color: #ffffff;
        color: #1e293b;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

ROLE_ACCESS_INFO = {
    "guest": "Read-only (`SELECT`) on `customers`, `products`, `orders`, `payments`.",
    "sales": "Read & Write on `customers`, `products`, `orders`.",
    "finance": "Read & Write on `orders`, `payments`.",
    "admin": "Full access on `customers`, `products`, `orders`, `payments`.",
}

# Gate the entire app behind authenticated user session
if "user" not in st.session_state:
    _, col, _ = st.columns([1, 1.4, 1])
    with col:
        st.markdown("## 🗄️ SQL Assistant")
        st.caption("Sign in with your role credentials to query the database.")
        with st.form("login_form"):
            username = st.text_input("Username", placeholder="e.g. sales")
            password = st.text_input("Password", type="password", placeholder="Enter password")
            sign_in = st.form_submit_button("Sign in", type="primary", use_container_width=True)

        if sign_in:
            user = authenticate_user(username.strip(), password)
            if user:
                st.session_state["user"] = user
                st.rerun()
            else:
                st.error("Invalid username or password.")
    st.stop()

current_user = st.session_state["user"]
role = current_user["role"]

with st.sidebar:
    st.markdown("### 👤 Account")
    st.write(f"**User:** {current_user['username']}")
    st.markdown(f"**Role:** <span class='role-badge'>{role}</span>", unsafe_allow_html=True)
    st.divider()
    st.markdown("### 🔐 Permissions")
    st.markdown(f"<div class='perm-card'>{ROLE_ACCESS_INFO.get(role, '')}</div>", unsafe_allow_html=True)
    st.divider()
    if st.button("Logout", use_container_width=True):
        del st.session_state["user"]
        st.rerun()

st.markdown("## 🗄️ Natural Language to SQL")
st.caption("Ask a question or request a data change in plain English.")

with st.form("query_form"):
    col_input, col_btn = st.columns([5, 1])
    with col_input:
        question = st.text_input(
            "Query",
            label_visibility="collapsed",
            placeholder="e.g. How many customers are in each country?",
        )
    with col_btn:
        submitted = st.form_submit_button("Run Query", type="primary", use_container_width=True)

if submitted:
    if not question.strip():
        st.warning("Please enter a question.")
    else:
        with st.spinner("Generating SQL and querying MySQL..."):
            result = agent_graph.invoke({
                "question": question.strip(),
                "role": role,
                "retries": 0,
                "affected_rows": 0,
            })

        sql = result.get("sql")
        error = result.get("error")
        rows = result.get("rows")
        affected_rows = result.get("affected_rows", 0)

        if sql:
            with st.expander("Generated SQL", expanded=True):
                st.code(sql, language="sql")

        if error:
            st.error(f"Error: {error}")
        elif rows is not None:
            st.subheader(f"Results ({len(rows)} rows)")
            if rows:
                st.dataframe(rows, use_container_width=True)
            else:
                st.info("Query ran successfully, but returned no rows.")
        else:
            st.success(f"Query executed successfully. Affected rows: **{affected_rows}**")
