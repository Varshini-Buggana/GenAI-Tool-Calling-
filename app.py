import streamlit as st
import requests

# Page Configuration
st.set_page_config(
    page_title="AI Search Dashboard",
    page_icon="🤖",
    layout="wide"
)

# Application Title
st.title("AI Search Dashboard")

# Sidebar
st.sidebar.title("Navigation")
menu = st.sidebar.radio(
    "Menu",
    ["Dashboard"]
)

# Dashboard Page
if menu == "Dashboard":
    st.header("Dashboard")
    col1, col2 = st.columns(2)

    # Web Search Option
    with col1:
        st.subheader("Web Search")
        st.write("Search information from the web.")
        if st.button("Web Search", use_container_width=True):
            st.session_state.show_web = True

    # DB Calling Option
    with col2:
        st.subheader("DB Calling")
        st.write("Search information from the database.")
        if st.button("DB Calling", use_container_width=True):
            st.session_state.show_db = True

    # Web Search Dialog
    @st.dialog("Web Search")
    def web_search_dialog():
        query = st.text_input(
            "Enter your search query"
        )
        if st.button("Search"):
            if query:
                with st.spinner("Searching the web..."):
                    try:
                        response = requests.post(
                            "http://127.0.0.1:8000/web-search",
                            json={"query": query}
                        )
                        if response.status_code == 200:
                            data = response.json()
                            st.subheader("Search Answer")
                            answer = data["answer"]
                            if isinstance(answer, list):
                                for item in answer:
                                    if item.get("type") == "text":
                                        st.markdown(item.get("text", ""))
                            else:
                                st.markdown(answer)
                            with st.expander("View Sources"):
                                st.text(data["sources"])
                        else:
                            st.error(response.json()["detail"])
                    except requests.exceptions.RequestException:
                        st.error("Backend connection failed.")
            else:
                st.warning("Please enter a search query.")


    # DB Calling Dialog
    @st.dialog("DB Calling")
    def db_calling_dialog():
        query = st.text_input(
            "Enter your database query"
        )
        if st.button("Search"):
            if query:
                with st.spinner("Searching database..."):
                    try:
                        response = requests.post(
                            "http://127.0.0.1:8000/db-search",
                            json={"query": query}
                        )
                        if response.status_code == 200:
                            data = response.json()
                            st.subheader("Search Results")
                            st.write("Generated SQL:")
                            st.code(
                                data["sql_query"],
                                language="sql"
                            )
                            st.write("Database Records:")
                            if data["results"]:
                                st.dataframe(
                                    data["results"],
                                    use_container_width=True
                                )
                            else:
                                st.info("No records found.")
                        else:
                            st.error(response.json()["detail"])
                    except requests.exceptions.RequestException:
                        st.error("Backend connection failed.")
            else:
                st.warning("Please enter a database query.")


    # Open Dialogs
    if st.session_state.get("show_web", False):
        st.session_state.show_web = False
        web_search_dialog()

    if st.session_state.get("show_db", False):
        st.session_state.show_db = False
        db_calling_dialog()