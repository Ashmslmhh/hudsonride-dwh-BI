"""Koneksi ke data mart memakai role hr_dashboard (hanya boleh membaca schema mart).

Dua sumber kredensial:
  - Docker lokal: environment variable PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD (DWH lokal)
  - Streamlit Community Cloud (PGHOST tidak ada): bagian [postgres] di Secrets aplikasi (salinan mart di Neon)
"""
import os

import pandas as pd
import streamlit as st
from sqlalchemy import URL, create_engine, text


def is_cloud():
    """True bila dashboard membaca salinan mart di cloud (tidak ada PGHOST, kredensial dari Secrets).

    PGHOST dicek lebih dulu supaya di Docker lokal st.secrets tidak pernah disentuh
    (mengakses st.secrets tanpa secrets.toml memunculkan pesan error di halaman)."""
    return not os.environ.get('PGHOST')


def _settings():
    if is_cloud():
        return dict(st.secrets['postgres'])
    return {
        'host': os.environ['PGHOST'],
        'port': os.environ.get('PGPORT', '5432'),
        'dbname': os.environ.get('PGDATABASE', 'hudsonride_dw'),
        'user': os.environ.get('PGUSER', 'hr_dashboard'),
        'password': os.environ.get('PGPASSWORD'),
        'sslmode': os.environ.get('PGSSLMODE', 'prefer'),
    }


@st.cache_resource(show_spinner=False)
def engine():
    s = _settings()
    url = URL.create(
        'postgresql+psycopg2',
        username=s.get('user', 'hr_dashboard'),
        password=s.get('password'),
        host=s.get('host', 'localhost'),
        port=int(s.get('port', 5432)),
        database=s.get('dbname', 'hudsonride_dw'),
    )
    # pool_pre_ping: Neon mematikan compute saat idle, koneksi lama dibuka ulang otomatis
    return create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2, pool_recycle=240,
                         connect_args={'sslmode': s.get('sslmode', 'prefer'), 'connect_timeout': 15})


@st.cache_data(ttl=600, max_entries=300, show_spinner=False)
def q(sql, params=None):
    """Jalankan query baca dan kembalikan DataFrame. Hasil di-cache 10 menit, maksimal 300 hasil
    (membatasi memori di Streamlit Community Cloud). Spinner bawaan dimatikan: v2 memakai
    indikator muat kustom (roda sepeda) dari ui.CSS."""
    with engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params or {})


def run(query):
    """query = (sql, params) dari modul queries."""
    sql, params = query
    return q(sql, params)
