"""
app.py — Presentation Layer (Streamlit)
=======================================
Sistem Informasi Manajemen Operasional & Kasir Bima Laundry.
"""
from __future__ import annotations

import urllib.parse
from datetime import date
import time
from typing import Any, Callable, Optional

import pandas as pd
import streamlit as st
from mysql.connector import Error as MySQLError

from config.database import describe_db_error
from dao import laundry_dao as dao

SHOP_NAME = "Bima Laundry"
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

WORK_LABEL = {
    "Received": "🔵 Received",
    "Washed": "🟣 Washed",
    "Ironed": "🟠 Ironed",
    "Ready for Pickup": "🟢 Ready for Pickup",
    "Picked Up": "⚪ Picked Up",
}
WORK_COLOR = {
    "Received": "blue",
    "Washed": "violet",
    "Ironed": "orange",
    "Ready for Pickup": "green",
    "Picked Up": "gray",
}
PAY_LABEL = {"Paid": "✅ Paid", "Unpaid": "🔴 Unpaid"}
PAY_COLOR = {"Paid": "green", "Unpaid": "red"}

COL_LABELS = {
    "OrderID": "No. Order", "CustomerID": "ID Pelanggan", "CustomerName": "Pelanggan",
    "Name": "Nama", "HP": "No. HP", "Address": "Alamat",
    "OperatorID": "ID Operator", "OperatorName": "Operator", "Role": "Peran",
    "OrderDate": "Tgl Order", "CompletionDate": "Tgl Selesai",
    "WorkStatus": "Status Cucian", "PaymentStatus": "Status Bayar",
    "PaymentMethod": "Metode Bayar", "TotalBill": "Total Tagihan",
    "Service_TypeID": "ID Kategori", "TypeName": "Kategori Layanan",
    "ServiceCount": "Jml Layanan",
    "ServiceID": "ID Layanan", "ServiceName": "Layanan", "UnitType": "Satuan",
    "BaseUnitPrice": "Tarif Dasar", "EffectiveDate": "Tgl Berlaku", "IsActive": "Status Tarif",
    "Quantity": "Qty", "UnitPriceCharged": "Harga Satuan", "Subtotal": "Subtotal",
    "InventoryID": "ID Item", "ItemName": "Nama Item", "StockQty": "Stok",
    "Unit": "Unit", "MinStock": "Stok Min", "UnitCost": "Harga Beli/Unit",
    "UsagePerUnit": "Takaran / Unit Layanan", "TotalUsedInOrders": "Total Terpakai",
    "StockStatus": "Status Stok", "OrderCount": "Jml Order", "TotalQty": "Total Qty",
    "Revenue": "Omzet", "Contribution": "Kontribusi (%)", "TotalSpent": "Total Belanja",
    "DaysSinceOrder": "Hari Sejak Order", "Method": "Metode", "Income": "Pemasukan",
    "Tanggal": "Tanggal Order", "PaidRevenue": "Omzet Lunas",
    "UnpaidRevenue": "Belum Lunas", "MaterialCost": "Biaya Bahan",
    "GrossMargin": "Selisih Kotor", "RemainingStockValue": "Nilai Aset Stok",
}
MONEY_COLS = {
   "TotalBill", "Subtotal", "UnitPriceCharged", "BaseUnitPrice",
    "UnitCost", "Revenue", "TotalSpent", "Income",
    "PaidRevenue", "UnpaidRevenue", "MaterialCost", "GrossMargin", "RemainingStockValue",
}
DATETIME_COLS = {"OrderDate", "CompletionDate"}
DATE_ONLY_COLS = {"EffectiveDate"}


def rupiah(value: Any) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return "-"
    return "Rp " + f"{int(round(float(value))):,}".replace(",", ".")


def fmt_dt(value: Any) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{value.day:02d} {BULAN[value.month - 1]} {value.year} {value.hour:02d}:{value.minute:02d}"


def fmt_date(value: Any) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{value.day:02d} {BULAN[value.month - 1]} {value.year}"


def _dash(value: Any) -> Any:
    if value is None or (not isinstance(value, str) and pd.isna(value)) or value == "":
        return "-"
    return value


def _stock_label(value: str) -> str:
    if value.startswith("KRITIS"):
        return "🔴 " + value
    if value.startswith("WASPADA"):
        return "🟠 " + value
    return "🟢 " + value


def prettify(rows: list[dict], hide: tuple = ()) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.drop(columns=[c for c in hide if c in df.columns])
    for col in list(df.columns):
        if col in MONEY_COLS:
            df[col] = df[col].map(rupiah)
        elif col in DATETIME_COLS:
            df[col] = df[col].map(fmt_dt)
        elif col in DATE_ONLY_COLS:
            df[col] = df[col].map(fmt_date)
        elif col == "WorkStatus":
            df[col] = df[col].map(lambda v: WORK_LABEL.get(v, v))
        elif col == "PaymentStatus":
            df[col] = df[col].map(lambda v: PAY_LABEL.get(v, v))
        elif col == "StockStatus":
            df[col] = df[col].map(_stock_label)
        elif col == "IsActive":
            df[col] = df[col].map(lambda v: "🟢 Active" if v == "Active" else "⚪ Inactive")
        elif col in ("PaymentMethod", "Address"):
            df[col] = df[col].map(_dash)
    return df.rename(columns=COL_LABELS)


def show_table(rows: list[dict], hide: tuple = (), empty_msg: str = "Belum ada data.") -> None:
    if not rows:
        st.info(empty_msg)
        return
    st.dataframe(prettify(rows, hide), hide_index=True)


def work_badge(status: str) -> str:
    return f":{WORK_COLOR.get(status, 'gray')}[**{status}**]"


def pay_badge(status: str, method: Optional[str] = None) -> str:
    text = status if not method else f"{status} · {method}"
    return f":{PAY_COLOR.get(status, 'gray')}[**{text}**]"


def inject_css() -> None:
    st.markdown(
        """
        <style>
        [data-testid="stMetric"] {
            background: rgba(128, 128, 128, 0.08);
            border: 1px solid rgba(128, 128, 128, 0.22);
            padding: 14px 18px;
            border-radius: 10px;
        }
        [data-testid="stSidebar"] .block-container { padding-top: 1rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def flash(message: str, kind: str = "success") -> None:
    st.session_state.setdefault("_flash", []).append((kind, message))


def show_flash() -> None:
    for kind, message in st.session_state.pop("_flash", []):
        getattr(st, kind)(message)


def nonce_key(base: str, group: str) -> str:
    return f"{base}_{st.session_state.get('_nonce_' + group, 0)}"


def bump(group: str) -> None:
    st.session_state["_nonce_" + group] = st.session_state.get("_nonce_" + group, 0) + 1


def act(fn: Callable, *args: Any, **kwargs: Any) -> tuple[bool, Any]:
    try:
        result = fn(*args, **kwargs)
    except dao.BusinessRuleError as exc:
        st.warning(f"⚠️ {exc}")
        return False, None
    except MySQLError as exc:
        headline, raw = describe_db_error(exc)
        st.error(f"🛑 **Operasi ditolak.** {headline}")
        with st.expander("Detail teknis", expanded=False):
            st.code(raw)
        return False, None
    return True, result


def pick(label: str, options: list, fmt: Callable, key: str) -> Optional[str]:
    if not options:
        st.info("Belum ada data untuk dipilih.")
        return None
    return st.selectbox(label, options, format_func=fmt, key=key)


# ===========================================================================
# HALAMAN LOGIN (TERPISAH)
# ===========================================================================
@st.cache_resource
def _login_guard() -> dict[str, dict[str, float]]:
    """Penyimpanan state percobaan login di sisi server agar tidak hilang saat browser di-refresh."""
    return {}


def _check_lock(key: str) -> int:
    guard = _login_guard()
    entry = guard.get(key)
    if not entry:
        return 0
    remaining = int(entry.get("lock_until", 0.0) - time.time())
    if remaining <= 0 and entry.get("lock_until", 0.0) > 0:
        guard.pop(key, None)
        return 0
    return max(0, remaining)


def _record_failure(key: str, max_attempts: int = 5, lock_seconds: int = 30) -> tuple[int, bool]:
    guard = _login_guard()
    entry = guard.setdefault(key, {"attempts": 0, "lock_until": 0.0})
    entry["attempts"] = int(entry["attempts"]) + 1
    if entry["attempts"] >= max_attempts:
        entry["lock_until"] = time.time() + lock_seconds
        entry["attempts"] = 0
        return max_attempts, True
    return int(entry["attempts"]), False


def page_login() -> None:
    _, center, _ = st.columns([1.2, 1.6, 1.2])
    with center:
        st.markdown("<br>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown(f"## 🧺 {SHOP_NAME}")
            st.caption("Sistem Informasi Manajemen Operasional & Kasir — Silakan masuk untuk melanjutkan.")
            st.divider()
            show_flash()

            last_key = st.session_state.get("last_login_key", "_global")
            remaining = max(_check_lock("_global"), _check_lock(last_key))

            if remaining > 0:
                st.error(
                    f"Terlalu banyak percobaan login gagal. "
                    f"Silakan tunggu **{remaining} detik** sebelum mencoba lagi."
                )
                time.sleep(1)
                st.rerun()

            with st.form("login_form"):
                login_id = st.text_input("ID Operator / Nama Staf", placeholder="Contoh: OP01 atau Dewi")
                password = st.text_input("Password", type="password", placeholder="Masukkan password")
                submitted = st.form_submit_button("Masuk", type="primary", use_container_width=True)

                if submitted:
                    norm_key = f"user:{login_id.strip().lower()}" if login_id.strip() else "_global"
                    st.session_state["last_login_key"] = norm_key

                    # Cek kembali sebelum query ke database (antisipasi input akun yang sedang dikunci)
                    wait_sec = max(_check_lock("_global"), _check_lock(norm_key))
                    if wait_sec > 0:
                        st.rerun()

                    try:
                        user = dao.authenticate_operator(login_id, password)
                        if user is None:
                            attempts, locked_user = _record_failure(norm_key, max_attempts=5, lock_seconds=30)
                            _, locked_global = _record_failure("_global", max_attempts=10, lock_seconds=30)
                            if locked_user or locked_global:
                                st.rerun()
                            st.error(f"ID Operator/Nama atau password tidak sesuai (percobaan {attempts}/5).")
                        else:
                            guard = _login_guard()
                            guard.pop(norm_key, None)
                            guard.pop("_global", None)
                            st.session_state["current_user"] = user
                            st.rerun()
                    except dao.BusinessRuleError as exc:
                        st.warning(f"⚠️ {exc}")
                    except (MySQLError, RuntimeError) as exc:
                        if isinstance(exc, MySQLError):
                            headline, raw = describe_db_error(exc)
                            st.error(f"🛑 Tidak dapat terhubung ke database. {headline}")
                            with st.expander("Detail teknis"):
                                st.code(raw)
                        else:
                            st.error(f"🛑 {exc}")

# ===========================================================================
# Nota digital
# ===========================================================================
def wa_number(hp: str) -> str:
    digits = "".join(ch for ch in (hp or "") if ch.isdigit())
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    return digits


def build_wa_text(order: dict, items: list[dict]) -> str:
    line = "-" * 30
    lines = [
        f"*{SHOP_NAME.upper()}*",
        f"Nota No. {order['OrderID']}",
        f"Tanggal  : {fmt_dt(order['OrderDate'])}",
        f"Pelanggan: {order['CustomerName']}",
        line,
    ]
    for it in items:
        lines.append(f"{it['ServiceName']} [{it['TypeName']}]")
        lines.append(
            f"  {it['Quantity']} {it['UnitType']} x {rupiah(it['UnitPriceCharged'])} = {rupiah(it['Subtotal'])}"
        )
    pay = order["PaymentStatus"] + (f" ({order['PaymentMethod']})" if order["PaymentMethod"] else "")
    lines += [
        line,
        f"*TOTAL: {rupiah(order['TotalBill'])}*",
        f"Status cucian: {order['WorkStatus']}",
        f"Pembayaran   : {pay}",
        "",
        f"Terima kasih telah mencuci di {SHOP_NAME} 🙏",
    ]
    return "\n".join(lines)


def render_receipt(order_id: str) -> None:
    order = dao.get_order(order_id)
    if order is None:
        st.info(f"Order {order_id} tidak ditemukan.")
        return
    items = dao.get_order_items(order_id)
    with st.container(border=True):
        st.markdown(f"### 🧺 {SHOP_NAME} — Nota #{order['OrderID']}")
        c1, c2 = st.columns(2)
        c1.markdown(
            f"**Pelanggan:** {order['CustomerName']}  \n**No. HP:** {order['HP']}  \n"
            f"**Kasir:** {order['OperatorName']}"
        )
        c2.markdown(
            f"**Tanggal order:** {fmt_dt(order['OrderDate'])}  \n"
            f"**Tanggal selesai:** {fmt_dt(order['CompletionDate'])}  \n"
            f"**Status:** {work_badge(order['WorkStatus'])} · {pay_badge(order['PaymentStatus'], order['PaymentMethod'])}"
        )
        show_table(items, hide=("ServiceID",), empty_msg="Order ini belum memiliki item.")
        st.markdown(f"#### Total Tagihan: {rupiah(order['TotalBill'])}")
    wa_text = build_wa_text(order, items)
    st.caption("Teks nota siap salin untuk WhatsApp pelanggan:")
    st.code(wa_text, language=None)
    number = wa_number(order["HP"])
    if number:
        st.link_button(
            "📲 Buka WhatsApp pelanggan",
            f"https://wa.me/{number}?text={urllib.parse.quote(wa_text)}",
        )


# ===========================================================================
# HALAMAN: Dashboard & Laporan
# ===========================================================================
def _tab_invoice() -> None:
    st.subheader("Rincian Nota Digital & Kalkulasi Tagihan")
    rows = dao.report_invoice_detail()
    order_ids = sorted({r["OrderID"] for r in rows})
    chosen = st.selectbox("Filter nomor order", ["Semua"] + order_ids, key="rep_invoice_filter")
    if chosen != "Semua":
        rows = [r for r in rows if r["OrderID"] == chosen]
    show_table(rows)


def _tab_service_ranking() -> None:
    st.subheader("Peringkat Layanan & Kategori Terlaris")
    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown("**Per Item Layanan**")
        rows = dao.report_service_ranking()
        total = sum(r["Revenue"] for r in rows)
        for r in rows:
            r["Contribution"] = round(r["Revenue"] * 100 / total, 1) if total else 0.0
        show_table(rows)
        if rows and total:
            st.bar_chart(pd.DataFrame(rows).set_index("ServiceName")["Revenue"])
    with c2:
        st.markdown("**Per Kategori Layanan**")
        cat_rows = dao.report_category_revenue()
        show_table(cat_rows)
        if cat_rows and any(r["Revenue"] for r in cat_rows):
            st.bar_chart(pd.DataFrame(cat_rows).set_index("TypeName")["Revenue"])


def _tab_pending() -> None:
    st.subheader("Cucian Belum Diambil & Tagihan Belum Lunas")
    rows = dao.report_pending_orders()
    c1, c2 = st.columns(2)
    c1.metric("Cucian belum diambil", sum(1 for r in rows if r["WorkStatus"] != "Picked Up"))
    c2.metric("Order belum lunas", sum(1 for r in rows if r["PaymentStatus"] == "Unpaid"))
    show_table(rows, empty_msg="Tidak ada cucian tertunda maupun tagihan belum lunas.")


def _tab_low_stock() -> None:
    st.subheader("Status Stok Bahan Baku & Pemakaian")
    show_table(dao.report_low_stock(), empty_msg="Belum ada data inventaris.")


def _tab_customers() -> None:
    st.subheader("Analisis Pelanggan")
    t_loyal, t_none = st.tabs(["Pelanggan loyal", "Belum pernah memesan"])
    with t_loyal:
        threshold = st.number_input("Ambang total belanja (Rp)", min_value=0, value=50000, step=10000,
                                    key="rep_loyal_threshold")
        show_table(dao.report_loyal_customers(threshold),
                   empty_msg="Belum ada pelanggan yang mencapai ambang tersebut.")
    with t_none:
        show_table(dao.report_customers_without_orders(),
                   empty_msg="Semua pelanggan terdaftar sudah pernah memesan.")


def _tab_operator_payment() -> None:
    st.subheader("Kinerja Operator & Rekap Metode Pembayaran")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Omzet per operator**")
        rows = dao.report_operator_performance()
        show_table(rows)
        if rows and any(r["Revenue"] for r in rows):
            st.bar_chart(pd.DataFrame(rows).set_index("OperatorName")["Revenue"])
    with c2:
        st.markdown("**Pemasukan lunas: Cash vs Bank Transfer**")
        rows = dao.report_payment_method()
        show_table(rows, empty_msg="Belum ada pembayaran lunas.")
        if rows:
            st.bar_chart(pd.DataFrame(rows).set_index("Method")["Income"])


def page_dashboard(op: dict) -> None:
    is_admin = op["Role"] == "Admin"
    st.header("📊 Dashboard & Laporan")
    kpi = dao.get_kpis()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Pesanan", kpi["TotalOrders"])
    c2.metric("Cucian Aktif (Belum Diambil)", kpi["ActiveOrders"])
    if is_admin:
        c3.metric("Pendapatan Lunas (Paid)", rupiah(kpi["PaidRevenue"]))
    else:
        c3.metric("Order Belum Lunas", kpi["UnpaidOrders"])
    c4.metric("Bahan Baku Kritis/Waspada", kpi["CriticalStock"])
    if is_admin:
        st.caption(f"Tagihan belum lunas: **{rupiah(kpi['UnpaidAmount'])}** dari {kpi['UnpaidOrders']} order.")
    else:
        st.caption("Laporan keuangan dan omzet hanya tersedia untuk Admin.")

    tabs_def: list[tuple[str, Callable]] = [("🧾 Nota & Tagihan", _tab_invoice)]
    if is_admin:
        tabs_def.append(("🏆 Layanan & Kategori", _tab_service_ranking))
    tabs_def.append(("⏳ Belum Diambil / Lunas", _tab_pending))
    tabs_def.append(("📦 Stok & Pemakaian", _tab_low_stock))
    if is_admin:
        tabs_def.append(("👥 Pelanggan", _tab_customers))
        tabs_def.append(("💼 Operator & Pembayaran", _tab_operator_payment))

    tabs = st.tabs([title for title, _ in tabs_def])
    for tab, (_, renderer) in zip(tabs, tabs_def):
        with tab:
            renderer()

# ===========================================================================
# HALAMAN: Omzet & Pengeluaran (Admin)
# ===========================================================================
def page_finance(op: dict) -> None:
    if op["Role"] != "Admin":
        st.error("Halaman Omzet & Pengeluaran hanya dapat diakses oleh Admin.")
        return

    st.header("💰 Omzet & Pengeluaran Bahan Baku")
    st.caption(
        "Rekap pemasukan transaksi (Paid/Unpaid) dan estimasi biaya pemakaian bahan baku "
        "berdasarkan takaran resep (SERVICE_MATERIAL) serta harga beli satuan (INVENTORY)."
    )

    summary = dao.get_financial_summary()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Omzet Lunas (Paid)", rupiah(summary["PaidRevenue"]))
    c2.metric("Tagihan Belum Lunas", rupiah(summary["UnpaidRevenue"]))
    c3.metric("Biaya Bahan Terpakai", rupiah(summary["TotalMaterialCost"]))
    c4.metric("Selisih Kotor (Omzet - Bahan)", rupiah(summary["GrossMargin"]))

    m1, m2, m3 = st.columns(3)
    m1.info(f"💵 Pemasukan Tunai (Cash): **{rupiah(summary['CashRevenue'])}**")
    m2.info(f"🏦 Pemasukan Transfer: **{rupiah(summary['TransferRevenue'])}**")
    m3.info(f"📦 Nilai Aset Stok Tersisa: **{rupiah(summary['RemainingStockValue'])}**")

    st.divider()
    st.subheader("📈 Rekap Harian Omzet & Biaya Bahan Baku")
    daily_rows = dao.report_daily_finance()
    if daily_rows:
        df_chart = pd.DataFrame(daily_rows).set_index("Tanggal")[["PaidRevenue", "MaterialCost"]]
        df_chart = df_chart.rename(columns={"PaidRevenue": "Omzet Lunas", "MaterialCost": "Biaya Bahan"})
        st.bar_chart(df_chart)
    show_table(daily_rows, empty_msg="Belum ada data transaksi untuk ditampilkan.")

    st.divider()
    st.subheader("🧴 Rincian Biaya Pemakaian per Item Bahan Baku")
    show_table(dao.report_material_expense_breakdown(), empty_msg="Belum ada data inventaris.")            

# ===========================================================================
# HALAMAN: Kasir (POS)
# ===========================================================================
def page_pos(op: dict) -> None:
    st.header("🧾 Kasir — Order Baru")
    cart: dict[str, int] = st.session_state.setdefault("cart", {})
    left, right = st.columns([3, 2], gap="large")
    total = 0

    with left:
        st.subheader("1. Pelanggan")
        with st.expander("➕ Tambah pelanggan baru (cepat)"):
            with st.form("quick_customer"):
                q_id = st.text_input("CustomerID", value=dao.next_customer_id(), key=nonce_key("qc_id", "qc"))
                q_name = st.text_input("Nama *", key=nonce_key("qc_name", "qc"))
                q_hp = st.text_input("No. HP *", key=nonce_key("qc_hp", "qc"))
                q_addr = st.text_input("Alamat", key=nonce_key("qc_addr", "qc"))
                if st.form_submit_button("Simpan pelanggan"):
                    ok, _ = act(dao.insert_customer, q_id, q_name, q_hp, q_addr)
                    if ok:
                        st.session_state["pos_customer"] = q_id.strip()
                        bump("qc")
                        flash(f"Pelanggan {q_id.strip()} ditambahkan dan dipilih untuk order ini.")
                        st.rerun()

        customers = dao.search_customers()
        cmap = {c["CustomerID"]: c for c in customers}
        if st.session_state.get("pos_customer") not in cmap:
            st.session_state.pop("pos_customer", None)
        customer_id = pick(
            "Pilih pelanggan terdaftar", list(cmap),
            lambda i: f"{i} — {cmap[i]['Name']} ({cmap[i]['HP']})", "pos_customer",
        )

        order_id = st.text_input(
            "Nomor order (OrderID)", value=dao.next_order_id(),
            help="Terisi otomatis dengan nomor urut berikutnya.",
        )

        st.subheader("2. Layanan")
        services = dao.get_services(active_only=True)
        smap = {s["ServiceID"]: s for s in services}
        if not smap:
            st.info("Tidak ada layanan aktif yang tersedia.")
        else:
            a1, a2, a3 = st.columns([3, 1, 1], vertical_alignment="bottom")
            sid = a1.selectbox(
                "Layanan", list(smap),
                format_func=lambda i: (
                    f"{i} — [{smap[i]['TypeName']}] {smap[i]['ServiceName']} "
                    f"({rupiah(smap[i]['BaseUnitPrice'])}/{smap[i]['UnitType']})"
                ),
                key="pos_service",
            )
            qty = a2.number_input("Qty", min_value=1, value=1, step=1, key="pos_qty")
            if a3.button("Tambah", key="pos_add"):
                cart[sid] = cart.get(sid, 0) + int(qty)

        st.markdown("**Keranjang**")
        for stale in [k for k in cart if k not in smap]:
            cart.pop(stale)
        if not cart:
            st.info("Keranjang kosong. Tambahkan minimal 1 layanan.")
        else:
            h = st.columns([4, 1, 2, 2, 1])
            for col, text in zip(h, ["Layanan", "Qty", "Harga", "Subtotal", ""]):
                col.caption(text)
            for sid_, q in list(cart.items()):
                svc = smap[sid_]
                subtotal = q * svc["BaseUnitPrice"]
                total += subtotal
                r = st.columns([4, 1, 2, 2, 1], vertical_alignment="center")
                r[0].write(f"{svc['ServiceName']} ({svc['UnitType']})")
                r[1].write(str(q))
                r[2].write(rupiah(svc["BaseUnitPrice"]))
                r[3].write(rupiah(subtotal))
                if r[4].button("🗑️", key=f"rm_{sid_}", help="Hapus dari keranjang"):
                    cart.pop(sid_)
                    st.rerun()
            if st.button("Kosongkan keranjang", key="pos_clear"):
                cart.clear()
                st.rerun()

    with right:
        st.subheader("3. Pembayaran")
        pay_status = st.radio("Status pembayaran", dao.PAYMENT_STATUSES[::-1], horizontal=True, key="pos_pay_status")
        pay_method: Optional[str] = None
        if pay_status == "Paid":
            pay_method = st.radio("Metode pembayaran", dao.PAYMENT_METHODS, horizontal=True, key="pos_pay_method")
        else:
            st.caption("Pembayaran akan dicatat saat cucian diambil atau dilunasi.")
        st.metric("Estimasi total tagihan", rupiah(total))
        st.caption(f"Kasir: {op['OperatorID']} — {op['OperatorName']}")
        st.caption("Harga satuan dikunci saat transaksi disimpan dan stok bahan baku otomatis terpotong sesuai takaran.")
        if st.button("💾 Simpan Transaksi", type="primary", key="pos_save"):
            if not cart:
                st.warning("⚠️ Keranjang kosong. Tambahkan minimal 1 layanan sebelum menyimpan.")
            elif not customer_id:
                st.warning("⚠️ Pilih pelanggan terlebih dahulu.")
            else:
                ok, _ = act(dao.create_order, order_id, customer_id, op["OperatorID"],
                            pay_status, pay_method, dict(cart))
                if ok:
                    st.session_state["last_receipt"] = order_id.strip()
                    st.session_state["cart"] = {}
                    flash(f"✅ Transaksi {order_id.strip()} berhasil disimpan.")
                    st.rerun()

    last = st.session_state.get("last_receipt")
    if last:
        st.divider()
        st.subheader("Nota digital terakhir")
        render_receipt(last)
        if st.button("Tutup nota", key="close_receipt"):
            st.session_state.pop("last_receipt", None)
            st.rerun()


# ===========================================================================
# HALAMAN: Order & Status
# ===========================================================================
def _order_actions(order: dict) -> None:
    oid = order["OrderID"]
    idx = dao.WORK_STATUSES.index(order["WorkStatus"])

    st.markdown("**Progres pengerjaan**")
    steps = []
    for i, s in enumerate(dao.WORK_STATUSES):
        if i < idx:
            steps.append(f"✓ {s}")
        elif i == idx:
            steps.append(work_badge(s))
        else:
            steps.append(s)
    st.markdown("  →  ".join(steps))
    if idx < len(dao.WORK_STATUSES) - 1:
        nxt = dao.WORK_STATUSES[idx + 1]
        if nxt == "Picked Up" and order["PaymentStatus"] == "Unpaid":
            st.caption("Catatan: order ini belum lunas. Pastikan pembayaran diterima sebelum cucian diserahkan.")
        if st.button(f"⏩ Majukan ke '{nxt}'", key=f"adv_{oid}"):
            ok, new_status = act(dao.advance_work_status, oid)
            if ok:
                flash(f"Order {oid} dimajukan ke '{new_status}'.")
                st.rerun()
    else:
        st.success("Cucian sudah diambil pelanggan.")

    st.divider()
    st.markdown("**Pembayaran**")
    if order["PaymentStatus"] == "Unpaid":
        method = st.radio("Metode pembayaran", dao.PAYMENT_METHODS, horizontal=True, key=f"pay_m_{oid}")
        if st.button("💰 Tandai Lunas", key=f"pay_b_{oid}"):
            ok, _ = act(dao.mark_order_paid, oid, method)
            if ok:
                flash(f"Order {oid} dilunasi via {method}.")
                st.rerun()
    else:
        st.success(f"Lunas via {order['PaymentMethod'] or 'metode tidak tercatat'}.")

    st.divider()
    st.markdown("**Hapus order**")
    st.caption("Menghapus order akan mengembalikan stok bahan baku yang terpakai. Tindakan ini tidak dapat dibatalkan.")
    confirm = st.checkbox(f"Saya yakin ingin menghapus order {oid}", key=f"del_c_{oid}")
    if st.button("🗑️ Hapus order", key=f"del_b_{oid}", disabled=not confirm):
        ok, _ = act(dao.delete_order, oid)
        if ok:
            if st.session_state.get("last_receipt") == oid:
                st.session_state.pop("last_receipt", None)
            flash(f"Order {oid} dihapus.")
            st.rerun()


def page_orders(op: dict) -> None:
    st.header("📋 Order & Pelacakan Status")
    f1, f2, f3 = st.columns([1, 1, 2])
    work = f1.selectbox("Status cucian", ["Semua"] + dao.WORK_STATUSES, key="ord_work")
    pay = f2.selectbox("Status bayar", ["Semua"] + dao.PAYMENT_STATUSES, key="ord_pay")
    keyword = f3.text_input("Cari (no. order / nama / HP)", key="ord_kw")

    orders = dao.get_orders(
        None if work == "Semua" else work,
        None if pay == "Semua" else pay,
        keyword,
    )
    st.caption(f"{len(orders)} order ditemukan.")
    show_table(orders, hide=("CustomerID", "OperatorID"), empty_msg="Tidak ada order yang cocok dengan filter.")
    if not orders:
        return

    omap = {o["OrderID"]: o for o in orders}
    st.divider()
    selected = st.selectbox(
        "Pilih order untuk melihat detail dan aksi", list(omap),
        format_func=lambda i: f"{i} — {omap[i]['CustomerName']} — {rupiah(omap[i]['TotalBill'])}",
    )
    order = dao.get_order(selected)
    if order is None:
        st.info("Order tidak ditemukan.")
        return
    with st.expander(f"Detail & aksi order {selected}", expanded=True):
        st.markdown(f"{work_badge(order['WorkStatus'])} · {pay_badge(order['PaymentStatus'], order['PaymentMethod'])}")
        t_items, t_receipt, t_actions = st.tabs(["Item pesanan", "Nota digital", "Aksi"])
        with t_items:
            items = dao.get_order_items(selected)
            show_table(items, empty_msg="Order ini tidak memiliki item.")
            st.markdown(f"**Total tagihan: {rupiah(order['TotalBill'])}**")
            st.caption("Harga satuan pada transaksi ini bersifat tetap sesuai tarif saat order dibuat.")
        with t_receipt:
            render_receipt(selected)
        with t_actions:
            _order_actions(order)


# ===========================================================================
# HALAMAN: Pelanggan
# ===========================================================================
def page_customers(op: dict) -> None:
    st.header("👥 Pelanggan")
    t_list, t_add, t_edit, t_del = st.tabs(["Daftar & cari", "Tambah", "Ubah", "Hapus"])

    with t_list:
        keyword = st.text_input("Cari (ID / nama / HP)", key="cust_kw")
        show_table(dao.search_customers(keyword), empty_msg="Pelanggan tidak ditemukan.")

    with t_add:
        with st.form("add_customer"):
            cid = st.text_input("CustomerID", value=dao.next_customer_id(), key=nonce_key("ac_id", "ac"))
            name = st.text_input("Nama *", key=nonce_key("ac_name", "ac"))
            hp = st.text_input("No. HP *", key=nonce_key("ac_hp", "ac"))
            addr = st.text_input("Alamat", key=nonce_key("ac_addr", "ac"))
            if st.form_submit_button("Simpan pelanggan", type="primary"):
                ok, _ = act(dao.insert_customer, cid, name, hp, addr)
                if ok:
                    bump("ac")
                    flash(f"Pelanggan {cid.strip()} ditambahkan.")
                    st.rerun()

    customers = dao.search_customers()
    cmap = {c["CustomerID"]: c for c in customers}
    fmt = lambda i: f"{i} — {cmap[i]['Name']}"

    with t_edit:
        cid = pick("Pilih pelanggan", list(cmap), fmt, "cust_edit_sel")
        if cid:
            cur = cmap[cid]
            with st.form(f"edit_customer_{cid}"):
                name = st.text_input("Nama *", value=cur["Name"], key=f"ec_name_{cid}")
                hp = st.text_input("No. HP *", value=cur["HP"], key=f"ec_hp_{cid}")
                addr = st.text_input("Alamat", value=cur["Address"] or "", key=f"ec_addr_{cid}")
                if st.form_submit_button("Simpan perubahan", type="primary"):
                    ok, _ = act(dao.update_customer, cid, name, hp, addr)
                    if ok:
                        flash(f"Data pelanggan {cid} diperbarui.")
                        st.rerun()

    with t_del:
        cid = pick("Pilih pelanggan", list(cmap), fmt, "cust_del_sel")
        if cid:
            st.warning("Pelanggan yang masih memiliki riwayat order tidak dapat dihapus.")
            confirm = st.checkbox(f"Saya yakin ingin menghapus {cid}", key=f"cust_del_c_{cid}")
            if st.button("🗑️ Hapus pelanggan", key=f"cust_del_b_{cid}", disabled=not confirm):
                ok, _ = act(dao.delete_customer, cid)
                if ok:
                    flash(f"Pelanggan {cid} dihapus.")
                    st.rerun()


# ===========================================================================
# HALAMAN: Katalog Layanan, Kategori, & Takaran Bahan
# ===========================================================================
def page_services(op: dict) -> None:
    st.header("🧴 Katalog Layanan, Kategori & Takaran Bahan")
    services = dao.get_services()
    service_types = dao.get_service_types()
    materials = dao.get_service_materials()

    if op["Role"] != "Admin":
        t1, t2, t3 = st.tabs(["Katalog Layanan", "Kategori Layanan", "Takaran Bahan"])
        with t1:
            show_table(services, hide=("Service_TypeID",))
        with t2:
            show_table(service_types)
        with t3:
            show_table(materials)
        st.info("Perubahan katalog, kategori, tarif, dan takaran bahan hanya dapat dilakukan oleh Admin.")
        return

    t_list, t_add, t_edit, t_del, t_cat, t_mat = st.tabs(
        ["Katalog", "Tambah Layanan", "Ubah Tarif/Status", "Hapus", "Kategori", "Takaran Bahan"]
    )
    smap = {s["ServiceID"]: s for s in services}
    stmap = {st_item["Service_TypeID"]: st_item for st_item in service_types}
    st_ids = list(stmap)
    st_fmt = lambda i: f"{i} — {stmap[i]['TypeName']}"
    s_fmt = lambda i: f"{i} — [{smap[i]['TypeName']}] {smap[i]['ServiceName']} ({rupiah(smap[i]['BaseUnitPrice'])}/{smap[i]['UnitType']})"

    with t_list:
        show_table(services, hide=("Service_TypeID",), empty_msg="Katalog layanan masih kosong.")

    with t_add:
        if not st_ids:
            st.warning("Tambahkan minimal 1 kategori layanan terlebih dahulu.")
        else:
            with st.form("add_service"):
                sid = st.text_input("ServiceID", value=dao.next_service_id(), key=nonce_key("as_id", "as"))
                st_id = st.selectbox("Kategori Layanan", st_ids, format_func=st_fmt, key=nonce_key("as_cat", "as"))
                name = st.text_input("Nama layanan *", key=nonce_key("as_name", "as"))
                unit = st.selectbox("Satuan", dao.UNIT_TYPES, key=nonce_key("as_unit", "as"))
                price = st.number_input("Tarif dasar per satuan (Rp)", value=0, step=500, key=nonce_key("as_price", "as"))
                eff_date = st.date_input("Tanggal berlaku", value=date.today(), key=nonce_key("as_date", "as"))
                is_act = st.selectbox("Status tarif", dao.SERVICE_STATUSES, key=nonce_key("as_act", "as"))
                if st.form_submit_button("Simpan layanan", type="primary"):
                    ok, _ = act(dao.insert_service, sid, st_id, name, unit, price, eff_date, is_act)
                    if ok:
                        bump("as")
                        flash(f"Layanan {sid.strip()} ditambahkan.")
                        st.rerun()

    with t_edit:
        sid = pick("Pilih layanan", list(smap), s_fmt, "svc_edit_sel")
        if sid:
            cur = smap[sid]
            st.caption("Mengubah tarif dasar tidak memengaruhi harga pada transaksi yang sudah tercatat sebelumnya.")
            with st.form(f"edit_service_{sid}"):
                cat_idx = st_ids.index(cur["Service_TypeID"]) if cur["Service_TypeID"] in stmap else 0
                st_id = st.selectbox("Kategori", st_ids, index=cat_idx, format_func=st_fmt, key=f"es_cat_{sid}")
                name = st.text_input("Nama layanan *", value=cur["ServiceName"], key=f"es_name_{sid}")
                unit = st.selectbox("Satuan", dao.UNIT_TYPES, index=dao.UNIT_TYPES.index(cur["UnitType"]), key=f"es_unit_{sid}")
                price = st.number_input("Tarif dasar per satuan (Rp)", value=int(cur["BaseUnitPrice"]), step=500, key=f"es_price_{sid}")
                eff_date = st.date_input("Tanggal berlaku", value=cur["EffectiveDate"], key=f"es_date_{sid}")
                is_act = st.selectbox("Status tarif", dao.SERVICE_STATUSES,
                                      index=dao.SERVICE_STATUSES.index(cur["IsActive"]), key=f"es_act_{sid}")
                if st.form_submit_button("Simpan perubahan", type="primary"):
                    ok, _ = act(dao.update_service, sid, st_id, name, unit, price, eff_date, is_act)
                    if ok:
                        flash(f"Layanan {sid} diperbarui.")
                        st.rerun()

    with t_del:
        sid = pick("Pilih layanan", list(smap), s_fmt, "svc_del_sel")
        if sid:
            st.warning("Layanan yang sudah pernah dipakai pada order atau komposisi bahan tidak dapat dihapus.")
            confirm = st.checkbox(f"Saya yakin ingin menghapus {sid}", key=f"svc_del_c_{sid}")
            if st.button("🗑️ Hapus layanan", key=f"svc_del_b_{sid}", disabled=not confirm):
                ok, _ = act(dao.delete_service, sid)
                if ok:
                    flash(f"Layanan {sid} dihapus.")
                    st.rerun()

    with t_cat:
        st.subheader("Kategori Layanan")
        show_table(service_types)
        c1, c2 = st.columns(2)
        with c1:
            with st.form("add_service_type"):
                new_stid = st.text_input("ID Kategori", value=dao.next_service_type_id(), key=nonce_key("ast_id", "ast"))
                new_stname = st.text_input("Nama Kategori *", key=nonce_key("ast_name", "ast"))
                if st.form_submit_button("Tambah Kategori", type="primary"):
                    ok, _ = act(dao.insert_service_type, new_stid, new_stname)
                    if ok:
                        bump("ast")
                        flash(f"Kategori {new_stid.strip()} ditambahkan.")
                        st.rerun()
        with c2:
            del_stid = pick("Hapus kategori (hanya jika belum memiliki layanan)", st_ids, st_fmt, "del_stid_sel")
            if del_stid and st.button("🗑️ Hapus Kategori", key="del_stid_btn"):
                ok, _ = act(dao.delete_service_type, del_stid)
                if ok:
                    flash(f"Kategori {del_stid} dihapus.")
                    st.rerun()

    with t_mat:
        st.subheader("Komposisi Bahan Baku per Layanan")
        st.caption("Menentukan jumlah bahan baku yang otomatis berkurang untuk setiap 1 unit layanan.")
        show_table(materials, empty_msg="Belum ada takaran bahan baku yang diatur.")
        inv_items = dao.get_inventory()
        imap = {i["InventoryID"]: i for i in inv_items}
        if smap and imap:
            c1, c2 = st.columns(2)
            with c1:
                with st.form("upsert_sm"):
                    m_sid = st.selectbox("Layanan", list(smap), format_func=s_fmt, key="sm_sid")
                    m_iid = st.selectbox(
                        "Bahan Baku", list(imap),
                        format_func=lambda i: f"{i} — {imap[i]['ItemName']} ({imap[i]['Unit']})",
                        key="sm_iid",
                    )
                    m_usage = st.number_input("Takaran per unit layanan", min_value=1, value=1, step=1)
                    if st.form_submit_button("Simpan / Perbarui Takaran", type="primary"):
                        ok, _ = act(dao.upsert_service_material, m_sid, m_iid, m_usage)
                        if ok:
                            flash(f"Takaran bahan untuk {m_sid} disimpan.")
                            st.rerun()
            with c2:
                if materials:
                    pair_opts = [(m["ServiceID"], m["InventoryID"], f"{m['ServiceID']} ({m['ServiceName']}) -> {m['ItemName']}") for m in materials]
                    chosen_pair = st.selectbox("Pilih relasi bahan untuk dihapus", pair_opts, format_func=lambda x: x[2])
                    if st.button("🗑️ Hapus Takaran Bahan", key="del_sm_btn"):
                        ok, _ = act(dao.delete_service_material, chosen_pair[0], chosen_pair[1])
                        if ok:
                            flash("Takaran bahan dihapus.")
                            st.rerun()


# ===========================================================================
# HALAMAN: Inventaris (Operator biasa tidak bisa menghapus)
# ===========================================================================
def page_inventory(op: dict) -> None:
    st.header("📦 Inventaris Bahan Baku")
    is_admin = op["Role"] == "Admin"
    items = dao.get_inventory()
    operators = dao.get_operators()
    imap = {i["InventoryID"]: i for i in items}
    omap = {o["OperatorID"]: o for o in operators}
    ofmt = lambda i: f"{i} — {omap[i]['OperatorName']}"
    ifmt = lambda i: f"{i} — {imap[i]['ItemName']} (stok {imap[i]['StockQty']} {imap[i]['Unit']})"

    critical = [i for i in items if i["StockQty"] <= i["MinStock"]]
    if critical:
        st.warning(f"{len(critical)} item berada di batas minimum atau di bawahnya: "
                   + ", ".join(i["ItemName"] for i in critical))

    tab_names = ["Daftar", "Tambah item", "Restock", "Pemakaian Manual", "Ubah item"]
    if is_admin:
        tab_names.append("Hapus")
    tabs = st.tabs(tab_names)
    t_list, t_add, t_in, t_out, t_edit = tabs[:5]

    op_ids = list(omap)
    default_op = op_ids.index(op["OperatorID"]) if op["OperatorID"] in omap else 0

    with t_list:
        show_table(items, hide=("OperatorID",), empty_msg="Inventaris masih kosong.")
        st.caption("Stok otomatis berkurang saat order dibuat sesuai takaran bahan baku per layanan.")

    with t_add:
        with st.form("add_inventory"):
            iid = st.text_input("InventoryID", value=dao.next_inventory_id(), key=nonce_key("ai_id", "ai"))
            name = st.text_input("Nama item *", key=nonce_key("ai_name", "ai"))
            resp = st.selectbox("Operator penanggung jawab", op_ids, index=default_op, format_func=ofmt,
                                key=nonce_key("ai_op", "ai"))
            stock = st.number_input("Stok awal", value=0, step=1, key=nonce_key("ai_stock", "ai"))
            unit = st.selectbox("Unit", dao.INVENTORY_UNITS, key=nonce_key("ai_unit", "ai"))
            min_stock = st.number_input("Stok minimum", value=0, step=1, key=nonce_key("ai_min", "ai"))
            cost = st.number_input("Harga beli per unit (Rp)", value=0, step=500, key=nonce_key("ai_cost", "ai"))
            if st.form_submit_button("Simpan item", type="primary"):
                ok, _ = act(dao.insert_inventory, iid, resp, name, stock, unit, min_stock, cost)
                if ok:
                    bump("ai")
                    flash(f"Item {iid.strip()} ditambahkan.")
                    st.rerun()

    with t_in:
        iid = pick("Pilih item", list(imap), ifmt, "inv_in_sel")
        if iid:
            with st.form(f"restock_{iid}"):
                qty = st.number_input("Jumlah stok masuk", min_value=1, value=1, step=1, key=f"in_q_{iid}")
                if st.form_submit_button("Tambah stok", type="primary"):
                    ok, _ = act(dao.restock_inventory, iid, qty)
                    if ok:
                        flash(f"Stok {imap[iid]['ItemName']} bertambah {int(qty)} {imap[iid]['Unit']}.")
                        st.rerun()

    with t_out:
        iid = pick("Pilih item", list(imap), ifmt, "inv_out_sel")
        if iid:
            st.caption("Jumlah pemakaian tidak dapat melebihi sisa stok yang tersedia.")
            with st.form(f"usage_{iid}"):
                qty = st.number_input("Jumlah dipakai / audit keluar", min_value=1, value=1, step=1, key=f"out_q_{iid}")
                if st.form_submit_button("Kurangi stok", type="primary"):
                    ok, _ = act(dao.adjust_usage_inventory, iid, qty)
                    if ok:
                        flash(f"Stok {imap[iid]['ItemName']} berkurang {int(qty)} {imap[iid]['Unit']}.")
                        st.rerun()

    with t_edit:
        iid = pick("Pilih item", list(imap), ifmt, "inv_edit_sel")
        if iid:
            cur = imap[iid]
            with st.form(f"edit_inventory_{iid}"):
                name = st.text_input("Nama item *", value=cur["ItemName"], key=f"ei_name_{iid}")
                resp_idx = op_ids.index(cur["OperatorID"]) if cur["OperatorID"] in omap else 0
                resp = st.selectbox("Operator penanggung jawab", op_ids, index=resp_idx, format_func=ofmt,
                                    key=f"ei_op_{iid}")
                unit_idx = dao.INVENTORY_UNITS.index(cur["Unit"]) if cur["Unit"] in dao.INVENTORY_UNITS else 0
                unit = st.selectbox("Unit", dao.INVENTORY_UNITS, index=unit_idx, key=f"ei_unit_{iid}")
                min_stock = st.number_input("Stok minimum", value=int(cur["MinStock"]), step=1, key=f"ei_min_{iid}")
                cost = st.number_input("Harga beli per unit (Rp)", value=int(cur["UnitCost"]), step=500,
                                       key=f"ei_cost_{iid}")
                if st.form_submit_button("Simpan perubahan", type="primary"):
                    ok, _ = act(dao.update_inventory, iid, resp, name, unit, min_stock, cost)
                    if ok:
                        flash(f"Item {iid} diperbarui.")
                        st.rerun()

    if is_admin:
        with tabs[5]:
            iid = pick("Pilih item", list(imap), ifmt, "inv_del_sel")
            if iid:
                confirm = st.checkbox(f"Saya yakin ingin menghapus item {iid}", key=f"inv_del_c_{iid}")
                if st.button("🗑️ Hapus item", key=f"inv_del_b_{iid}", disabled=not confirm):
                    ok, _ = act(dao.delete_inventory, iid)
                    if ok:
                        flash(f"Item {iid} dihapus.")
                        st.rerun()


# ===========================================================================
# HALAMAN: Manajemen Operator (Admin)
# ===========================================================================
def page_operators(op: dict) -> None:
    st.header("👤 Manajemen Operator")
    operators = dao.get_operators()
    omap = {o["OperatorID"]: o for o in operators}
    fmt = lambda i: f"{i} — {omap[i]['OperatorName']} [{omap[i]['Role']}]"
    t_list, t_add, t_edit, t_del = st.tabs(["Daftar", "Tambah", "Ubah", "Hapus"])

    with t_list:
        show_table(operators)

    with t_add:
        with st.form("add_operator"):
            oid = st.text_input("OperatorID", key=nonce_key("ao_id", "ao"), help="Contoh: OP03")
            name = st.text_input("Nama operator *", key=nonce_key("ao_name", "ao"))
            role = st.selectbox("Peran", dao.ROLES, index=1, key=nonce_key("ao_role", "ao"))
            pwd = st.text_input("Password awal *", type="password", key=nonce_key("ao_pwd", "ao"))
            if st.form_submit_button("Simpan operator", type="primary"):
                ok, _ = act(dao.insert_operator, oid, name, role, pwd)
                if ok:
                    bump("ao")
                    flash(f"Operator {oid.strip()} ditambahkan.")
                    st.rerun()

    with t_edit:
        oid = pick("Pilih operator", list(omap), fmt, "op_edit_sel")
        if oid:
            cur = omap[oid]
            with st.form(f"edit_operator_{oid}"):
                name = st.text_input("Nama operator *", value=cur["OperatorName"], key=f"eo_name_{oid}")
                role = st.selectbox("Peran", dao.ROLES, index=dao.ROLES.index(cur["Role"]), key=f"eo_role_{oid}")
                new_pwd = st.text_input("Password baru (kosongkan jika tidak diubah)", type="password",
                                        key=f"eo_pwd_{oid}")
                if st.form_submit_button("Simpan perubahan", type="primary"):
                    ok, _ = act(dao.update_operator, oid, name, role, new_pwd)
                    if ok:
                        flash(f"Operator {oid} diperbarui.")
                        st.rerun()

    with t_del:
        oid = pick("Pilih operator", list(omap), fmt, "op_del_sel")
        if oid:
            if oid == op["OperatorID"]:
                st.info("Akun yang sedang digunakan tidak dapat dihapus.")
            else:
                st.warning("Operator yang sudah tercatat pada order atau inventaris tidak dapat dihapus.")
                confirm = st.checkbox(f"Saya yakin ingin menghapus {oid}", key=f"op_del_c_{oid}")
                if st.button("🗑️ Hapus operator", key=f"op_del_b_{oid}", disabled=not confirm):
                    ok, _ = act(dao.delete_operator, oid)
                    if ok:
                        flash(f"Operator {oid} dihapus.")
                        st.rerun()


# ===========================================================================
# Main
# ===========================================================================
def main() -> None:
    st.set_page_config(page_title=f"{SHOP_NAME} — Kasir & Operasional", page_icon="🧺", layout="wide")
    inject_css()

    op: Optional[dict] = st.session_state.get("current_user")
    if op is None:
        page_login()
        return

    st.sidebar.title(f"🧺 {SHOP_NAME}")
    st.sidebar.markdown(
        f"**{op['OperatorName']}** (`{op['OperatorID']}`)  \n"
        f"Peran: **{op['Role']}**"
    )
    if st.sidebar.button("🚪 Keluar (Logout)", use_container_width=True):
        for k in ["current_user", "cart", "menu", "last_receipt"]:
            st.session_state.pop(k, None)
        flash("Anda telah keluar dari sistem.", kind="info")
        st.rerun()
    st.sidebar.divider()

    pages: dict[str, Callable[[dict], None]] = {
        "📊 Dashboard & Laporan": page_dashboard,
        "🧾 Kasir / Order Baru": page_pos,
        "📋 Order & Status": page_orders,
        "👥 Pelanggan": page_customers,
        "🧴 Katalog & Bahan": page_services,
        "📦 Inventaris": page_inventory,
    }
    if op["Role"] == "Admin":
        pages["💰 Omzet & Pengeluaran"] = page_finance
        pages["👤 Manajemen Operator"] = page_operators

    if st.session_state.get("menu") not in pages:
        st.session_state["menu"] = next(iter(pages))
    st.sidebar.radio("Menu", list(pages), key="menu")

    show_flash()
    try:
        pages[st.session_state["menu"]](op)
    except MySQLError as exc:
        headline, raw = describe_db_error(exc)
        st.error(f"🛑 Terjadi kesalahan database. {headline}")
        with st.expander("Detail teknis", expanded=False):
            st.code(raw)


main()