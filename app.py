import streamlit as st
from auth import authenticate_user
from main import agent_graph

st.set_page_config(page_title="SQL Assistant", page_icon="🗄️", layout="wide")

st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
        color: #e2e8f0;
    }
    [data-testid="stSidebar"] {
        background-color: #0b1120;
        border-right: 1px solid #334155;
    }
    .role-badge {
        display: inline-block;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        background: linear-gradient(90deg, #06b6d4, #6366f1);
        color: #ffffff;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .stButton > button[kind="primary"],
    .stFormSubmitButton > button[kind="primary"] {
        background: linear-gradient(90deg, #06b6d4, #6366f1);
        border: none;
        color: #ffffff;
        border-radius: 8px;
        font-weight: 600;
    }
    .stButton > button {
        border-radius: 8px;
        border: 1px solid #334155;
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
    st.caption(ROLE_ACCESS_INFO.get(role, ""))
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
