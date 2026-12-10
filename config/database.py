"""
config/database.py
==================
Manajemen koneksi MySQL (berbasis file .env) dan helper eksekusi SQL.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from decimal import Decimal
from typing import Any, Iterator, Optional, Sequence

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import Error as MySQLError

load_dotenv()


def _get_setting(key: str, default: Optional[str] = None) -> Optional[str]:
    """Ambil konfigurasi dari st.secrets (saat deploy) atau .env / environment (lokal)."""
    try:
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return os.getenv(key, default)


def get_db_config() -> dict[str, Any]:
    """Baca konfigurasi koneksi database secara eksplisit tanpa fallback ke root."""
    required_keys = ["DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME"]
    missing = [k for k in required_keys if not _get_setting(k)]
    if missing:
        raise RuntimeError(
            f"Konfigurasi database belum lengkap ({', '.join(missing)}). "
            "Isi variabel tersebut di file .env (lokal) atau Streamlit Secrets (deploy)."
        )

    config: dict[str, Any] = {
        "host": _get_setting("DB_HOST"),
        "port": int(_get_setting("DB_PORT", "3306") or "3306"),
        "user": _get_setting("DB_USER"),
        "password": _get_setting("DB_PASSWORD"),
        "database": _get_setting("DB_NAME"),
        "charset": "utf8mb4",
        "connection_timeout": 10,
    }

    # Opsional: aktifkan sertifikat SSL jika memakai cloud MySQL (misal Aiven / TiDB)
    ssl_ca = _get_setting("DB_SSL_CA")
    if ssl_ca:
        config["ssl_ca"] = ssl_ca

    return config

def get_connection():
    return mysql.connector.connect(**get_db_config())


def _normalize(value: Any) -> Any:
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    return value


def _normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    return {key: _normalize(val) for key, val in row.items()}


def fetch_all(sql: str, params: Optional[Sequence[Any]] = None) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(sql, tuple(params) if params else ())
            return [_normalize_row(r) for r in cur.fetchall()]
        finally:
            cur.close()
    finally:
        conn.close()


def fetch_one(sql: str, params: Optional[Sequence[Any]] = None) -> Optional[dict[str, Any]]:
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


@contextmanager
def transaction() -> Iterator[Any]:
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()
        yield cur
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except MySQLError:
            pass
        raise
    finally:
        cur.close()
        conn.close()


def execute(sql: str, params: Optional[Sequence[Any]] = None) -> int:
    with transaction() as cur:
        cur.execute(sql, tuple(params) if params else ())
        return cur.rowcount


_ERRNO_HINTS: dict[int, str] = {
    1062: "ID atau kode tersebut sudah terdaftar. Gunakan kode lain.",
    1452: "Data referensi yang dipilih tidak ditemukan.",
    1451: "Data ini masih digunakan pada transaksi atau data lain sehingga tidak dapat dihapus.",
    1217: "Data ini masih memiliki data terkait sehingga tidak dapat dihapus.",
    1644: "Stok bahan baku di inventaris tidak mencukupi untuk pesanan ini. Transaksi dibatalkan.",
    3819: "Nilai yang dimasukkan tidak memenuhi ketentuan batas data (misalnya bernilai negatif).",
    4025: "Nilai yang dimasukkan tidak memenuhi ketentuan batas data.",
    1048: "Ada kolom wajib yang belum diisi.",
    1406: "Teks yang dimasukkan terlalu panjang.",
    1264: "Angka yang dimasukkan di luar batas yang diizinkan.",
    1366: "Format data tidak sesuai dengan kolom tujuan.",
    1265: "Data terpotong karena melebihi batas ukuran kolom.",
    1146: "Tabel tidak ditemukan. Pastikan database sudah terpasang dengan benar.",
    1049: "Database tidak ditemukan. Periksa DB_NAME pada file .env.",
    1045: "Akses database ditolak. Periksa DB_USER dan DB_PASSWORD pada file .env.",
    2003: "Tidak dapat terhubung ke server MySQL. Pastikan layanan MySQL aktif.",
    2002: "Tidak dapat terhubung ke server MySQL. Pastikan layanan MySQL aktif.",
    1213: "Terjadi bentrok transaksi; silakan coba lagi.",
    1205: "Waktu tunggu koneksi habis; silakan coba lagi.",
}


def describe_db_error(err: MySQLError) -> tuple[str, str]:
    errno = getattr(err, "errno", None)
    sqlstate = getattr(err, "sqlstate", None)
    message = getattr(err, "msg", None) or str(err)
    raw = f"{type(err).__name__} | errno={errno} | sqlstate={sqlstate}\n{message}"

    if errno in _ERRNO_HINTS:
        headline = _ERRNO_HINTS[errno]
    elif isinstance(err, mysql.connector.IntegrityError):
        headline = "Data melanggar aturan integritas database."
    elif isinstance(err, mysql.connector.DataError):
        headline = "Format atau nilai data tidak valid."
    elif isinstance(err, mysql.connector.DatabaseError):
        headline = "Permintaan ditolak oleh database."
    elif isinstance(err, mysql.connector.InterfaceError):
        headline = "Gagal terhubung ke server MySQL."
    else:
        headline = "Terjadi kesalahan pada database."
    return headline, raw