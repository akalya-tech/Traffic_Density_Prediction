
import mysql.connector
import streamlit as st


def get_connection():
    """
    Open a MySQL connection using the [mysql] section of secrets.toml.

    Required keys: host, user, password, database
    Optional keys (needed by most hosted databases):
        port    - default 3306
        ssl_ca  - path to a CA bundle; turns on certificate-checked TLS.
                  On Streamlit Cloud use "/etc/ssl/certs/ca-certificates.crt"
    """
    cfg = st.secrets["mysql"]

    params = {
        "host": cfg["host"],
        "user": cfg["user"],
        "password": cfg["password"],
        "database": cfg["database"],
        "port": int(cfg.get("port", 3306)),
        "connection_timeout": 10,
    }

    ssl_ca = cfg.get("ssl_ca")
    if ssl_ca:
        params["ssl_ca"] = ssl_ca
        params["ssl_verify_cert"] = True

    return mysql.connector.connect(**params)
