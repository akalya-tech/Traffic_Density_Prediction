
import mysql.connector
import streamlit as st


def get_connection():
    mysql_config = st.secrets["mysql"]

    connection = mysql.connector.connect(
        host=mysql_config["host"],
        user=mysql_config["user"],
        password=mysql_config["password"],
        database=mysql_config["database"]
    )

    return connection
