"""
dao/laundry_dao.py
==================
Data Access Object (DAO) Bima Laundry.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from config.database import execute, fetch_all, fetch_one, transaction

WORK_STATUSES = ["Received", "Washed", "Ironed", "Ready for Pickup", "Picked Up"]
PAYMENT_STATUSES = ["Paid", "Unpaid"]
PAYMENT_METHODS = ["Cash", "Bank Transfer"]
ROLES = ["Admin", "Operator"]
UNIT_TYPES = ["kg", "pcs"]
SERVICE_STATUSES = ["Active", "Inactive"]
INVENTORY_UNITS = ["bungkus", "kg", "liter", "pcs"]


class BusinessRuleError(Exception):
    """Kesalahan validasi operasional di sisi aplikasi."""


def _require(value: Any, label: str) -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        raise BusinessRuleError(f"{label} wajib diisi.")
    return text


def _optional(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _money(value: Any) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise BusinessRuleError("Nominal tidak valid.")


def _like(keyword: str) -> str:
    return f"%{keyword.strip()}%"


def _delete_one(sql: str, key: str, label: str) -> None:
    affected = execute(sql, (key,))
    if affected == 0:
        raise BusinessRuleError(f"{label} '{key}' tidak ditemukan.")


# ===========================================================================
# AUTENTIKASI & OPERATOR
# ===========================================================================
def authenticate_operator(identifier: str, password: str) -> Optional[dict]:
    ident = _require(identifier, "ID Operator atau Nama")
    pwd = _require(password, "Password")
    return fetch_one(
        "SELECT OperatorID, OperatorName, Role "
        "FROM OPERATOR "
        "WHERE (OperatorID = %s OR LOWER(OperatorName) = LOWER(%s)) "
        "  AND Password = SHA2(%s, 256) "
        "LIMIT 1",
        (ident, ident, pwd),
    )


def get_operators() -> list[dict]:
    return fetch_all(
        "SELECT OperatorID, OperatorName, Role FROM OPERATOR ORDER BY OperatorID"
    )


def insert_operator(operator_id: str, name: str, role: str, password: str) -> None:
    execute(
        "INSERT INTO OPERATOR (OperatorID, OperatorName, Role, Password) "
        "VALUES (%s, %s, %s, SHA2(%s, 256))",
        (
            _require(operator_id, "OperatorID"),
            _require(name, "Nama operator"),
            role,
            _require(password, "Password"),
        ),
    )


def update_operator(operator_id: str, name: str, role: str, new_password: Optional[str] = None) -> None:
    if new_password and new_password.strip():
        execute(
            "UPDATE OPERATOR SET OperatorName = %s, Role = %s, Password = SHA2(%s, 256) "
            "WHERE OperatorID = %s",
            (_require(name, "Nama operator"), role, new_password.strip(), operator_id),
        )
    else:
        execute(
            "UPDATE OPERATOR SET OperatorName = %s, Role = %s WHERE OperatorID = %s",
            (_require(name, "Nama operator"), role, operator_id),
        )


def delete_operator(operator_id: str) -> None:
    _delete_one("DELETE FROM OPERATOR WHERE OperatorID = %s", operator_id, "Operator")


# ===========================================================================
# CUSTOMER
# ===========================================================================
def next_customer_id() -> str:
    row = fetch_one(
        "SELECT COALESCE(MAX(CAST(SUBSTRING(CustomerID, 3) AS UNSIGNED)), 0) AS n "
        "FROM CUSTOMER WHERE CustomerID REGEXP '^CS[0-9]+$'"
    )
    return f"CS{int(row['n']) + 1:02d}"


def search_customers(keyword: Optional[str] = None) -> list[dict]:
    sql = (
        "SELECT c.CustomerID, c.Name, c.HP, c.Address, COUNT(o.OrderID) AS OrderCount "
        "FROM CUSTOMER c LEFT JOIN `ORDER` o ON o.CustomerID = c.CustomerID "
    )
    params: tuple = ()
    if keyword and keyword.strip():
        sql += "WHERE c.CustomerID LIKE %s OR c.Name LIKE %s OR c.HP LIKE %s "
        like = _like(keyword)
        params = (like, like, like)
    sql += "GROUP BY c.CustomerID, c.Name, c.HP, c.Address ORDER BY c.CustomerID"
    return fetch_all(sql, params)


def insert_customer(customer_id: str, name: str, hp: str, address: Optional[str]) -> None:
    execute(
        "INSERT INTO CUSTOMER (CustomerID, Name, HP, Address) VALUES (%s, %s, %s, %s)",
        (
            _require(customer_id, "CustomerID"),
            _require(name, "Nama pelanggan"),
            _require(hp, "No. HP"),
            _optional(address),
        ),
    )


def update_customer(customer_id: str, name: str, hp: str, address: Optional[str]) -> None:
    execute(
        "UPDATE CUSTOMER SET Name = %s, HP = %s, Address = %s WHERE CustomerID = %s",
        (
            _require(name, "Nama pelanggan"),
            _require(hp, "No. HP"),
            _optional(address),
            customer_id,
        ),
    )


def delete_customer(customer_id: str) -> None:
    _delete_one("DELETE FROM CUSTOMER WHERE CustomerID = %s", customer_id, "Pelanggan")


# ===========================================================================
# SERVICE_TYPE
# ===========================================================================
def next_service_type_id() -> str:
    row = fetch_one(
        "SELECT COALESCE(MAX(CAST(SUBSTRING(Service_TypeID, 3) AS UNSIGNED)), 0) AS n "
        "FROM SERVICE_TYPE WHERE Service_TypeID REGEXP '^ST[0-9]+$'"
    )
    return f"ST{int(row['n']) + 1:02d}"


def get_service_types() -> list[dict]:
    return fetch_all(
        "SELECT st.Service_TypeID, st.TypeName, COUNT(s.ServiceID) AS ServiceCount "
        "FROM SERVICE_TYPE st LEFT JOIN SERVICE s ON s.Service_TypeID = st.Service_TypeID "
        "GROUP BY st.Service_TypeID, st.TypeName ORDER BY st.Service_TypeID"
    )


def insert_service_type(type_id: str, type_name: str) -> None:
    execute(
        "INSERT INTO SERVICE_TYPE (Service_TypeID, TypeName) VALUES (%s, %s)",
        (_require(type_id, "Service_TypeID"), _require(type_name, "Nama kategori")),
    )


def update_service_type(type_id: str, type_name: str) -> None:
    execute(
        "UPDATE SERVICE_TYPE SET TypeName = %s WHERE Service_TypeID = %s",
        (_require(type_name, "Nama kategori"), type_id),
    )


def delete_service_type(type_id: str) -> None:
    _delete_one("DELETE FROM SERVICE_TYPE WHERE Service_TypeID = %s", type_id, "Kategori layanan")


# ===========================================================================
# SERVICE
# ===========================================================================
def next_service_id() -> str:
    row = fetch_one(
        "SELECT COALESCE(MAX(CAST(SUBSTRING(ServiceID, 2) AS UNSIGNED)), 0) AS n "
        "FROM SERVICE WHERE ServiceID REGEXP '^S[0-9]+$'"
    )
    return f"S{int(row['n']) + 1:02d}"


def get_services(active_only: bool = False) -> list[dict]:
    sql = (
        "SELECT s.ServiceID, s.Service_TypeID, st.TypeName, s.ServiceName, "
        "       s.UnitType, s.BaseUnitPrice, s.EffectiveDate, s.IsActive "
        "FROM SERVICE s "
        "JOIN SERVICE_TYPE st ON st.Service_TypeID = s.Service_TypeID "
    )
    if active_only:
        sql += "WHERE s.IsActive = 'Active' "
    sql += "ORDER BY s.ServiceID"
    return fetch_all(sql)


def insert_service(
    service_id: str,
    service_type_id: str,
    name: str,
    unit_type: str,
    price: Any,
    effective_date: date,
    is_active: str = "Active",
) -> None:
    execute(
        "INSERT INTO SERVICE (ServiceID, Service_TypeID, ServiceName, UnitType, "
        "BaseUnitPrice, EffectiveDate, IsActive) VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (
            _require(service_id, "ServiceID"),
            _require(service_type_id, "Kategori layanan"),
            _require(name, "Nama layanan"),
            unit_type,
            _money(price),
            effective_date,
            is_active,
        ),
    )


def update_service(
    service_id: str,
    service_type_id: str,
    name: str,
    unit_type: str,
    price: Any,
    effective_date: date,
    is_active: str,
) -> None:
    execute(
        "UPDATE SERVICE SET Service_TypeID = %s, ServiceName = %s, UnitType = %s, "
        "BaseUnitPrice = %s, EffectiveDate = %s, IsActive = %s WHERE ServiceID = %s",
        (
            _require(service_type_id, "Kategori layanan"),
            _require(name, "Nama layanan"),
            unit_type,
            _money(price),
            effective_date,
            is_active,
            service_id,
        ),
    )


def delete_service(service_id: str) -> None:
    _delete_one("DELETE FROM SERVICE WHERE ServiceID = %s", service_id, "Layanan")


# ===========================================================================
# INVENTORY & SERVICE_MATERIAL
# ===========================================================================
_INVENTORY_SELECT = """
SELECT i.InventoryID, i.ItemName, i.StockQty, i.Unit, i.MinStock, i.UnitCost,
       i.OperatorID, op.OperatorName,
       CASE
           WHEN i.StockQty < i.MinStock  THEN 'KRITIS - Segera Beli'
           WHEN i.StockQty = i.MinStock  THEN 'WASPADA - Batas Minimum'
           ELSE 'Aman'
       END AS StockStatus
FROM INVENTORY i
JOIN OPERATOR op ON op.OperatorID = i.OperatorID
ORDER BY i.InventoryID
"""


def next_inventory_id() -> str:
    row = fetch_one(
        "SELECT COALESCE(MAX(CAST(InventoryID AS UNSIGNED)), 0) AS n "
        "FROM INVENTORY WHERE InventoryID REGEXP '^[0-9]+$'"
    )
    n = int(row["n"])
    return str(n + 1 if n > 0 else 101)


def get_inventory() -> list[dict]:
    return fetch_all(
        """
        SELECT InventoryID, ItemName, StockQty, Unit, MinStock, UnitCost,
               OperatorID, OperatorName, StockStatus
        FROM v_stok_inventaris
        ORDER BY InventoryID
        """
    )

def insert_inventory(
    inventory_id: str, operator_id: str, name: str,
    stock_qty: int, unit: str, min_stock: int, unit_cost: Any,
) -> None:
    execute(
        "INSERT INTO INVENTORY (InventoryID, OperatorID, ItemName, StockQty, Unit, MinStock, UnitCost) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s)",
        (
            _require(inventory_id, "InventoryID"), operator_id, _require(name, "Nama item"),
            int(stock_qty), unit, int(min_stock), _money(unit_cost),
        ),
    )


def update_inventory(
    inventory_id: str, operator_id: str, name: str,
    unit: str, min_stock: int, unit_cost: Any,
) -> None:
    execute(
        "UPDATE INVENTORY SET OperatorID = %s, ItemName = %s, Unit = %s, MinStock = %s, UnitCost = %s "
        "WHERE InventoryID = %s",
        (operator_id, _require(name, "Nama item"), unit, int(min_stock), _money(unit_cost), inventory_id),
    )


def restock_inventory(inventory_id: str, qty: int) -> None:
    if int(qty) <= 0:
        raise BusinessRuleError("Jumlah stok masuk harus lebih dari 0.")
    affected = execute(
        "UPDATE INVENTORY SET StockQty = StockQty + %s WHERE InventoryID = %s",
        (int(qty), inventory_id),
    )
    if affected == 0:
        raise BusinessRuleError(f"Item '{inventory_id}' tidak ditemukan.")


def adjust_usage_inventory(inventory_id: str, qty: int) -> None:
    if int(qty) <= 0:
        raise BusinessRuleError("Jumlah pemakaian harus lebih dari 0.")
    affected = execute(
        "UPDATE INVENTORY SET StockQty = StockQty - %s WHERE InventoryID = %s",
        (int(qty), inventory_id),
    )
    if affected == 0:
        raise BusinessRuleError(f"Item '{inventory_id}' tidak ditemukan.")


def delete_inventory(inventory_id: str) -> None:
    _delete_one("DELETE FROM INVENTORY WHERE InventoryID = %s", inventory_id, "Item inventaris")


def get_service_materials() -> list[dict]:
    return fetch_all(
        "SELECT sm.ServiceID, s.ServiceName, s.UnitType, "
        "       sm.InventoryID, i.ItemName, i.Unit, sm.UsagePerUnit "
        "FROM SERVICE_MATERIAL sm "
        "JOIN SERVICE s   ON s.ServiceID   = sm.ServiceID "
        "JOIN INVENTORY i ON i.InventoryID = sm.InventoryID "
        "ORDER BY sm.ServiceID, sm.InventoryID"
    )


def upsert_service_material(service_id: str, inventory_id: str, usage_per_unit: int) -> None:
    if int(usage_per_unit) <= 0:
        raise BusinessRuleError("Takaran pemakaian per unit harus lebih dari 0.")
    execute(
        "INSERT INTO SERVICE_MATERIAL (ServiceID, InventoryID, UsagePerUnit) "
        "VALUES (%s, %s, %s) "
        "ON DUPLICATE KEY UPDATE UsagePerUnit = VALUES(UsagePerUnit)",
        (service_id, inventory_id, int(usage_per_unit)),
    )


def delete_service_material(service_id: str, inventory_id: str) -> None:
    affected = execute(
        "DELETE FROM SERVICE_MATERIAL WHERE ServiceID = %s AND InventoryID = %s",
        (service_id, inventory_id),
    )
    if affected == 0:
        raise BusinessRuleError("Komposisi bahan layanan tersebut tidak ditemukan.")


# ===========================================================================
# ORDER & ORDER_DETAIL
# ===========================================================================
_ORDER_SELECT = """
SELECT o.OrderID, o.OrderDate, o.CompletionDate,
       c.CustomerID, c.Name AS CustomerName, c.HP,
       op.OperatorID, op.OperatorName,
       o.WorkStatus, o.PaymentStatus, o.PaymentMethod,
       fn_total_order(o.OrderID) AS TotalBill
FROM `ORDER` o
JOIN CUSTOMER c  ON c.CustomerID  = o.CustomerID
JOIN OPERATOR op ON op.OperatorID = o.OperatorID
{where}
ORDER BY o.OrderDate DESC, o.OrderID DESC
"""

def next_order_id() -> str:
    row = fetch_one(
        "SELECT COALESCE(MAX(CAST(OrderID AS UNSIGNED)), 0) AS n "
        "FROM `ORDER` WHERE OrderID REGEXP '^[0-9]+$'"
    )
    return f"{int(row['n']) + 1:03d}"


def create_order(
    order_id: str,
    customer_id: str,
    operator_id: str,
    payment_status: str,
    payment_method: Optional[str],
    items: dict[str, int],
) -> str:
    order_id = _require(order_id, "OrderID")
    if not items:
        raise BusinessRuleError("Satu order wajib memiliki minimal 1 item layanan.")
    for service_id, qty in items.items():
        if int(qty) <= 0:
            raise BusinessRuleError(f"Jumlah pesanan untuk layanan {service_id} harus lebih dari 0.")
    if payment_status not in PAYMENT_STATUSES:
        raise BusinessRuleError("Status pembayaran tidak valid.")
    if payment_status == "Unpaid":
        payment_method = None
    elif payment_method not in PAYMENT_METHODS:
        raise BusinessRuleError("Order berstatus Paid wajib memilih metode pembayaran.")

    with transaction() as cur:
        cur.execute(
            "INSERT INTO `ORDER` (OrderID, CustomerID, OperatorID, OrderDate, CompletionDate, "
            "WorkStatus, PaymentStatus, PaymentMethod) "
            "VALUES (%s, %s, %s, NOW(), NULL, 'Received', %s, %s)",
            (order_id, customer_id, operator_id, payment_status, payment_method),
        )
        for service_id, qty in items.items():
            cur.execute(
                "INSERT INTO ORDER_DETAIL (OrderID, ServiceID, Quantity, UnitPriceCharged) "
                "SELECT %s, s.ServiceID, %s, s.BaseUnitPrice "
                "FROM SERVICE s WHERE s.ServiceID = %s AND s.IsActive = 'Active'",
                (order_id, int(qty), service_id),
            )
            if cur.rowcount != 1:
                raise BusinessRuleError(
                    f"Layanan '{service_id}' tidak ditemukan atau sedang nonaktif; transaksi dibatalkan."
                )
    return order_id


def get_orders(
    work_status: Optional[str] = None,
    payment_status: Optional[str] = None,
    keyword: Optional[str] = None,
) -> list[dict]:
    conditions: list[str] = []
    params: list[Any] = []
    if work_status in WORK_STATUSES:
        conditions.append("o.WorkStatus = %s")
        params.append(work_status)
    if payment_status in PAYMENT_STATUSES:
        conditions.append("o.PaymentStatus = %s")
        params.append(payment_status)
    if keyword and keyword.strip():
        conditions.append("(o.OrderID LIKE %s OR c.Name LIKE %s OR c.HP LIKE %s)")
        like = _like(keyword)
        params.extend([like, like, like])
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    return fetch_all(_ORDER_SELECT.format(where=where), params)


def get_order(order_id: str) -> Optional[dict]:
    return fetch_one(_ORDER_SELECT.format(where="WHERE o.OrderID = %s"), (order_id,))


def get_order_items(order_id: str) -> list[dict]:
    return fetch_all(
        "SELECT od.ServiceID, st.TypeName, s.ServiceName, s.UnitType, od.Quantity, od.UnitPriceCharged, "
        "       od.Quantity * od.UnitPriceCharged AS Subtotal "
        "FROM ORDER_DETAIL od "
        "JOIN SERVICE s       ON s.ServiceID       = od.ServiceID "
        "JOIN SERVICE_TYPE st ON st.Service_TypeID = s.Service_TypeID "
        "WHERE od.OrderID = %s ORDER BY od.ServiceID",
        (order_id,),
    )


def advance_work_status(order_id: str) -> str:
    with transaction() as cur:
        cur.execute("SELECT WorkStatus FROM `ORDER` WHERE OrderID = %s FOR UPDATE", (order_id,))
        row = cur.fetchone()
        if row is None:
            raise BusinessRuleError(f"Order '{order_id}' tidak ditemukan.")
        current = row["WorkStatus"]
        idx = WORK_STATUSES.index(current)
        if idx >= len(WORK_STATUSES) - 1:
            raise BusinessRuleError("Order sudah berstatus 'Picked Up' dan tidak dapat dimajukan lagi.")
        nxt = WORK_STATUSES[idx + 1]
        if nxt == "Picked Up":
            cur.execute(
                "UPDATE `ORDER` SET WorkStatus = %s, CompletionDate = COALESCE(CompletionDate, NOW()) "
                "WHERE OrderID = %s",
                (nxt, order_id),
            )
        else:
            cur.execute("UPDATE `ORDER` SET WorkStatus = %s WHERE OrderID = %s", (nxt, order_id))
    return nxt


def mark_order_paid(order_id: str, method: str) -> None:
    if method not in PAYMENT_METHODS:
        raise BusinessRuleError("Pilih metode pembayaran: Cash atau Bank Transfer.")
    affected = execute(
        "UPDATE `ORDER` SET PaymentStatus = 'Paid', PaymentMethod = %s "
        "WHERE OrderID = %s AND PaymentStatus = 'Unpaid'",
        (method, order_id),
    )
    if affected == 0:
        raise BusinessRuleError("Order tidak ditemukan atau sudah berstatus Paid.")


def delete_order(order_id: str) -> None:
    with transaction() as cur:
        cur.execute("DELETE FROM ORDER_DETAIL WHERE OrderID = %s", (order_id,))
        cur.execute("DELETE FROM `ORDER` WHERE OrderID = %s", (order_id,))
        if cur.rowcount == 0:
            raise BusinessRuleError(f"Order '{order_id}' tidak ditemukan.")


# ===========================================================================
# DASHBOARD KPI & LAPORAN
# ===========================================================================
def get_kpis() -> dict:
    return fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM `ORDER`)                                        AS TotalOrders,
            (SELECT COUNT(*) FROM `ORDER` WHERE WorkStatus <> 'Picked Up')        AS ActiveOrders,
            (SELECT COALESCE(SUM(od.Quantity * od.UnitPriceCharged), 0)
               FROM ORDER_DETAIL od JOIN `ORDER` o ON o.OrderID = od.OrderID
              WHERE o.PaymentStatus = 'Paid')                                     AS PaidRevenue,
            (SELECT COALESCE(SUM(od.Quantity * od.UnitPriceCharged), 0)
               FROM ORDER_DETAIL od JOIN `ORDER` o ON o.OrderID = od.OrderID
              WHERE o.PaymentStatus = 'Unpaid')                                   AS UnpaidAmount,
            (SELECT COUNT(*) FROM `ORDER` WHERE PaymentStatus = 'Unpaid')         AS UnpaidOrders,
            (SELECT COUNT(*) FROM INVENTORY WHERE StockQty <= MinStock)           AS CriticalStock
        """
    )


def report_invoice_detail() -> list[dict]:
    return fetch_all(
        """
        SELECT OrderID, OrderDate, CustomerName, OperatorName,
               TypeName, ServiceName, UnitType, Quantity, UnitPriceCharged,
               Subtotal, TotalBill
        FROM v_nota_lengkap
        ORDER BY OrderID ASC, ServiceName ASC
        """
    )

def report_service_ranking() -> list[dict]:
    return fetch_all(
        """
        SELECT s.ServiceID, st.TypeName, s.ServiceName, s.UnitType, s.IsActive,
               COUNT(od.OrderID)                                   AS OrderCount,
               COALESCE(SUM(od.Quantity), 0)                       AS TotalQty,
               COALESCE(SUM(od.Quantity * od.UnitPriceCharged), 0) AS Revenue
        FROM SERVICE s
        INNER JOIN SERVICE_TYPE st ON st.Service_TypeID = s.Service_TypeID
        LEFT JOIN ORDER_DETAIL od  ON od.ServiceID      = s.ServiceID
        GROUP BY s.ServiceID, st.TypeName, s.ServiceName, s.UnitType, s.IsActive
        ORDER BY Revenue DESC, OrderCount DESC, s.ServiceID
        """
    )


def report_category_revenue() -> list[dict]:
    return fetch_all(
        """
        SELECT st.Service_TypeID, st.TypeName,
               COUNT(DISTINCT s.ServiceID)                         AS ServiceCount,
               COUNT(od.OrderID)                                   AS OrderCount,
               COALESCE(SUM(od.Quantity * od.UnitPriceCharged), 0) AS Revenue
        FROM SERVICE_TYPE st
        LEFT JOIN SERVICE s       ON s.Service_TypeID = st.Service_TypeID
        LEFT JOIN ORDER_DETAIL od ON od.ServiceID     = s.ServiceID
        GROUP BY st.Service_TypeID, st.TypeName
        ORDER BY Revenue DESC, st.Service_TypeID
        """
    )


def report_pending_orders() -> list[dict]:
    return fetch_all(
        """
        SELECT o.OrderID, c.Name AS CustomerName, c.HP, o.OrderDate,
               o.WorkStatus, o.PaymentStatus,
               COALESCE(SUM(od.Quantity * od.UnitPriceCharged), 0) AS TotalBill,
               DATEDIFF(NOW(), o.OrderDate) AS DaysSinceOrder
        FROM `ORDER` o
        JOIN CUSTOMER c ON c.CustomerID = o.CustomerID
        LEFT JOIN ORDER_DETAIL od ON od.OrderID = o.OrderID
        WHERE o.WorkStatus <> 'Picked Up' OR o.PaymentStatus = 'Unpaid'
        GROUP BY o.OrderID, c.Name, c.HP, o.OrderDate, o.WorkStatus, o.PaymentStatus
        ORDER BY o.OrderDate ASC, o.OrderID ASC
        """
    )


def report_low_stock() -> list[dict]:
    return fetch_all(
        """
        SELECT InventoryID, ItemName, StockQty, MinStock, Unit, UnitCost,
               OperatorName, TotalUsedInOrders, StockStatus
        FROM v_stok_inventaris
        ORDER BY (StockQty - MinStock) ASC, ItemName ASC
        """
    )


def report_loyal_customers(min_total: Any = 50000) -> list[dict]:
    return fetch_all(
        """
        SELECT c.CustomerID, c.Name, c.HP,
               COUNT(DISTINCT o.OrderID)                  AS OrderCount,
               SUM(od.Quantity * od.UnitPriceCharged)     AS TotalSpent
        FROM CUSTOMER c
        JOIN `ORDER` o        ON o.CustomerID = c.CustomerID
        JOIN ORDER_DETAIL od  ON od.OrderID   = o.OrderID
        GROUP BY c.CustomerID, c.Name, c.HP
        HAVING SUM(od.Quantity * od.UnitPriceCharged) >= %s
        ORDER BY TotalSpent DESC
        """,
        (_money(min_total),),
    )


def report_customers_without_orders() -> list[dict]:
    return fetch_all(
        """
        SELECT c.CustomerID, c.Name, c.HP, c.Address
        FROM CUSTOMER c
        LEFT JOIN `ORDER` o ON o.CustomerID = c.CustomerID
        WHERE o.OrderID IS NULL
        ORDER BY c.CustomerID
        """
    )


def report_operator_performance() -> list[dict]:
    return fetch_all(
        """
        SELECT op.OperatorID, op.OperatorName, op.Role,
               COUNT(DISTINCT o.OrderID)                           AS OrderCount,
               COALESCE(SUM(od.Quantity * od.UnitPriceCharged), 0) AS Revenue
        FROM OPERATOR op
        LEFT JOIN `ORDER` o       ON o.OperatorID = op.OperatorID
        LEFT JOIN ORDER_DETAIL od ON od.OrderID   = o.OrderID
        GROUP BY op.OperatorID, op.OperatorName, op.Role
        ORDER BY Revenue DESC, op.OperatorID
        """
    )


def report_payment_method() -> list[dict]:
    return fetch_all(
        """
        SELECT t.Method, COUNT(*) AS OrderCount, SUM(t.OrderTotal) AS Income
        FROM (
            SELECT o.OrderID,
                   COALESCE(o.PaymentMethod, 'Tidak Tercatat') AS Method,
                   SUM(od.Quantity * od.UnitPriceCharged)      AS OrderTotal
            FROM `ORDER` o
            JOIN ORDER_DETAIL od ON od.OrderID = o.OrderID
            WHERE o.PaymentStatus = 'Paid'
            GROUP BY o.OrderID, o.PaymentMethod
        ) t
        GROUP BY t.Method
        ORDER BY Income DESC
        """
    )

# ===========================================================================
# LAPORAN KEUANGAN: OMZET & BIAYA BAHAN BAKU
# ===========================================================================
def get_financial_summary() -> dict:
    """Ringkasan omzet lunas, piutang, biaya pemakaian bahan baku, dan nilai stok."""
    rev = fetch_one(
        """
        SELECT
            COALESCE(SUM(CASE WHEN o.PaymentStatus = 'Paid'
                THEN od.Quantity * od.UnitPriceCharged ELSE 0 END), 0) AS PaidRevenue,
            COALESCE(SUM(CASE WHEN o.PaymentStatus = 'Paid' AND o.PaymentMethod = 'Cash'
                THEN od.Quantity * od.UnitPriceCharged ELSE 0 END), 0) AS CashRevenue,
            COALESCE(SUM(CASE WHEN o.PaymentStatus = 'Paid' AND o.PaymentMethod = 'Bank Transfer'
                THEN od.Quantity * od.UnitPriceCharged ELSE 0 END), 0) AS TransferRevenue,
            COALESCE(SUM(CASE WHEN o.PaymentStatus = 'Unpaid'
                THEN od.Quantity * od.UnitPriceCharged ELSE 0 END), 0) AS UnpaidRevenue
        FROM `ORDER` o
        LEFT JOIN ORDER_DETAIL od ON od.OrderID = o.OrderID
        """
    ) or {}

    mat_cost = fetch_one(
        """
        SELECT
            COALESCE(SUM(od.Quantity * sm.UsagePerUnit * i.UnitCost), 0) AS TotalMaterialCost
        FROM ORDER_DETAIL od
        INNER JOIN SERVICE_MATERIAL sm ON sm.ServiceID = od.ServiceID
        INNER JOIN INVENTORY i         ON i.InventoryID = sm.InventoryID
        """
    ) or {}

    stock_val = fetch_one(
        """
        SELECT COALESCE(SUM(StockQty * UnitCost), 0) AS RemainingStockValue
        FROM INVENTORY
        """
    ) or {}

    paid = float(rev.get("PaidRevenue", 0) or 0)
    cost = float(mat_cost.get("TotalMaterialCost", 0) or 0)

    return {
        "PaidRevenue": paid,
        "CashRevenue": float(rev.get("CashRevenue", 0) or 0),
        "TransferRevenue": float(rev.get("TransferRevenue", 0) or 0),
        "UnpaidRevenue": float(rev.get("UnpaidRevenue", 0) or 0),
        "TotalMaterialCost": cost,
        "GrossMargin": paid - cost,
        "RemainingStockValue": float(stock_val.get("RemainingStockValue", 0) or 0),
    }


def report_daily_finance() -> list[dict]:
    """Rekap harian omzet, piutang, dan estimasi biaya bahan baku (aman ONLY_FULL_GROUP_BY)."""
    return fetch_all(
        """
        SELECT
            rev.Tanggal,
            rev.OrderCount,
            rev.PaidRevenue,
            rev.UnpaidRevenue,
            COALESCE(mat.MaterialCost, 0) AS MaterialCost,
            (rev.PaidRevenue - COALESCE(mat.MaterialCost, 0)) AS GrossMargin
        FROM (
            SELECT
                DATE(o.OrderDate) AS Tanggal,
                COUNT(DISTINCT o.OrderID) AS OrderCount,
                COALESCE(SUM(CASE WHEN o.PaymentStatus = 'Paid'
                    THEN od.Quantity * od.UnitPriceCharged ELSE 0 END), 0) AS PaidRevenue,
                COALESCE(SUM(CASE WHEN o.PaymentStatus = 'Unpaid'
                    THEN od.Quantity * od.UnitPriceCharged ELSE 0 END), 0) AS UnpaidRevenue
            FROM `ORDER` o
            LEFT JOIN ORDER_DETAIL od ON od.OrderID = o.OrderID
            GROUP BY DATE(o.OrderDate)
        ) rev
        LEFT JOIN (
            SELECT
                DATE(o.OrderDate) AS Tanggal,
                COALESCE(SUM(od.Quantity * sm.UsagePerUnit * i.UnitCost), 0) AS MaterialCost
            FROM `ORDER` o
            INNER JOIN ORDER_DETAIL od     ON od.OrderID = o.OrderID
            INNER JOIN SERVICE_MATERIAL sm ON sm.ServiceID = od.ServiceID
            INNER JOIN INVENTORY i         ON i.InventoryID = sm.InventoryID
            GROUP BY DATE(o.OrderDate)
        ) mat ON mat.Tanggal = rev.Tanggal
        ORDER BY rev.Tanggal ASC
        """
    )


def report_material_expense_breakdown() -> list[dict]:
    """Rincian pengeluaran biaya pemakaian bahan baku per item inventaris."""
    return fetch_all(
        """
        SELECT
            i.InventoryID,
            i.ItemName,
            i.Unit,
            i.UnitCost,
            COALESCE(SUM(od.Quantity * sm.UsagePerUnit), 0) AS TotalUsedInOrders,
            COALESCE(SUM(od.Quantity * sm.UsagePerUnit * i.UnitCost), 0) AS MaterialCost,
            i.StockQty,
            (i.StockQty * i.UnitCost) AS RemainingStockValue
        FROM INVENTORY i
        LEFT JOIN SERVICE_MATERIAL sm ON sm.InventoryID = i.InventoryID
        LEFT JOIN ORDER_DETAIL od     ON od.ServiceID = sm.ServiceID
        GROUP BY i.InventoryID, i.ItemName, i.Unit, i.UnitCost, i.StockQty
        ORDER BY MaterialCost DESC, i.InventoryID ASC
        """
    )