
import mysql.connector
import streamlit as st


def get_connection():
    config = st.secrets["mysql"]

    return mysql.connector.connect(
        host=config["host"],
        port=3306,
        user=config["user"],
        password=config["password"],
        database=config["database"]
    )
