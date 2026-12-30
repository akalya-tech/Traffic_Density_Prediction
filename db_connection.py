
from pathlib import Path

import mysql.connector
import streamlit as st


BASE_DIR = Path(__file__).parent


def get_connection():
    """
    Connect TRAFFIX to TiDB Cloud using Streamlit secrets.
    """

    cfg = st.secrets["mysql"]

    params = {
        "host": cfg["host"],
        "port": int(cfg.get("port", 4000)),
        "user": cfg["user"],
        "password": cfg["password"],
        "database": cfg["database"],
        "connection_timeout": 15,
        "ssl_ca": str(BASE_DIR / cfg.get("ssl_ca", "tidbcloud.pem")),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }

    return mysql.connector.connect(**params)
