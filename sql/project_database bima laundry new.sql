-- ============================================================================
-- BIMA LAUNDRY INTEGRATED DATABASE (8-TABLE FINAL SCHEMA)
-- Sesuai Report I (Output 1 - 3)
-- ============================================================================

DROP DATABASE IF EXISTS bima_laundry;
CREATE DATABASE bima_laundry
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE bima_laundry;

-- ============================================================================
-- 1. DDL: PEMBUATAN 8 TABEL & CONSTRAINT
-- ============================================================================

-- 1.1 Table: CUSTOMER
CREATE TABLE CUSTOMER (
    CustomerID VARCHAR(10)  NOT NULL,
    Name       VARCHAR(100) NOT NULL,
    HP         VARCHAR(20)  NOT NULL,
    Address    VARCHAR(255) NULL,
    CONSTRAINT pk_customer PRIMARY KEY (CustomerID)
);

-- 1.2 Table: OPERATOR (R5: dilengkapi kredensial Password SHA-256)
CREATE TABLE OPERATOR (
    OperatorID   VARCHAR(10)  NOT NULL,
    OperatorName VARCHAR(100) NOT NULL,
    Role         VARCHAR(20)  NOT NULL,
    Password     VARCHAR(64)  NOT NULL,
    CONSTRAINT pk_operator PRIMARY KEY (OperatorID),
    CONSTRAINT chk_operator_role CHECK (Role IN ('Admin', 'Operator'))
);

-- 1.3 Table: SERVICE_TYPE (R6: pemisah kategori layanan dari harga item)
CREATE TABLE SERVICE_TYPE (
    Service_TypeID VARCHAR(10)  NOT NULL,
    TypeName       VARCHAR(100) NOT NULL,
    CONSTRAINT pk_service_type PRIMARY KEY (Service_TypeID),
    CONSTRAINT uq_service_type_name UNIQUE (TypeName)
);

-- 1.4 Table: SERVICE (R6, R9: katalog layanan & pelacakan riwayat tarif)
CREATE TABLE SERVICE (
    ServiceID      VARCHAR(10)   NOT NULL,
    Service_TypeID VARCHAR(10)   NOT NULL,
    ServiceName    VARCHAR(100)  NOT NULL,
    UnitType       VARCHAR(10)   NOT NULL,
    BaseUnitPrice  DECIMAL(12,2) NOT NULL,
    EffectiveDate  DATE          NOT NULL,
    IsActive       VARCHAR(10)   NOT NULL DEFAULT 'Active',
    CONSTRAINT pk_service PRIMARY KEY (ServiceID),
    CONSTRAINT fk_service_type
        FOREIGN KEY (Service_TypeID) REFERENCES SERVICE_TYPE(Service_TypeID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT chk_service_unittype CHECK (UnitType IN ('kg', 'pcs')),
    CONSTRAINT chk_service_price CHECK (BaseUnitPrice >= 0),
    CONSTRAINT chk_service_isactive CHECK (IsActive IN ('Active', 'Inactive'))
);

-- 1.5 Table: INVENTORY (R11: stok bahan baku dalam satuan bungkus/pcs/kg/liter)
CREATE TABLE INVENTORY (
    InventoryID VARCHAR(10)   NOT NULL,
    OperatorID  VARCHAR(10)   NOT NULL,
    ItemName    VARCHAR(100)  NOT NULL,
    StockQty    INT           NOT NULL,
    Unit        VARCHAR(20)   NOT NULL,
    MinStock    INT           NOT NULL,
    UnitCost    DECIMAL(12,2) NOT NULL,
    CONSTRAINT pk_inventory PRIMARY KEY (InventoryID),
    CONSTRAINT fk_inventory_operator
        FOREIGN KEY (OperatorID) REFERENCES OPERATOR(OperatorID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT chk_inventory_stockqty CHECK (StockQty >= 0),
    CONSTRAINT chk_inventory_unit CHECK (Unit IN ('bungkus', 'kg', 'liter', 'pcs')),
    CONSTRAINT chk_inventory_minstock CHECK (MinStock >= 0),
    CONSTRAINT chk_inventory_unitcost CHECK (UnitCost >= 0)
);

-- 1.6 Table: SERVICE_MATERIAL (Tabel Asosiatif M:N Service <-> Inventory, R11)
CREATE TABLE SERVICE_MATERIAL (
    ServiceID    VARCHAR(10) NOT NULL,
    InventoryID  VARCHAR(10) NOT NULL,
    UsagePerUnit INT         NOT NULL,
    CONSTRAINT pk_service_material PRIMARY KEY (ServiceID, InventoryID),
    CONSTRAINT fk_sm_service
        FOREIGN KEY (ServiceID) REFERENCES SERVICE(ServiceID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_sm_inventory
        FOREIGN KEY (InventoryID) REFERENCES INVENTORY(InventoryID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT chk_sm_usage CHECK (UsagePerUnit > 0)
);

-- 1.7 Table: ORDER (R1, R5, R10)
CREATE TABLE `ORDER` (
    OrderID        VARCHAR(10) NOT NULL,
    CustomerID     VARCHAR(10) NOT NULL,
    OperatorID     VARCHAR(10) NOT NULL,
    OrderDate      DATETIME    NOT NULL,
    CompletionDate DATETIME    NULL,
    WorkStatus     VARCHAR(30) NOT NULL,
    PaymentStatus  VARCHAR(20) NOT NULL,
    PaymentMethod  VARCHAR(20) NULL,
    CONSTRAINT pk_order PRIMARY KEY (OrderID),
    CONSTRAINT fk_order_customer
        FOREIGN KEY (CustomerID) REFERENCES CUSTOMER(CustomerID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_order_operator
        FOREIGN KEY (OperatorID) REFERENCES OPERATOR(OperatorID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT chk_order_workstatus CHECK (
        WorkStatus IN ('Received', 'Washed', 'Ironed', 'Ready for Pickup', 'Picked Up')
    ),
    CONSTRAINT chk_order_paymentstatus CHECK (
        PaymentStatus IN ('Paid', 'Unpaid')
    ),
    CONSTRAINT chk_order_paymentmethod CHECK (
        PaymentMethod IN ('Cash', 'Bank Transfer') OR PaymentMethod IS NULL
    )
);

-- 1.8 Table: ORDER_DETAIL (Tabel Asosiatif M:N Order <-> Service, R4, R7, R8, R9)
CREATE TABLE ORDER_DETAIL (
    OrderID          VARCHAR(10)   NOT NULL,
    ServiceID        VARCHAR(10)   NOT NULL,
    Quantity         INT           NOT NULL,
    UnitPriceCharged DECIMAL(12,2) NOT NULL,
    CONSTRAINT pk_order_detail PRIMARY KEY (OrderID, ServiceID),
    CONSTRAINT fk_detail_order
        FOREIGN KEY (OrderID) REFERENCES `ORDER`(OrderID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_detail_service
        FOREIGN KEY (ServiceID) REFERENCES SERVICE(ServiceID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT chk_detail_quantity CHECK (Quantity > 0),
    CONSTRAINT chk_detail_unitprice CHECK (UnitPriceCharged >= 0)
);

-- ============================================================================
-- 2. TRIGGER OTOMATIS PEMOTONGAN STOK BAHAN BAKU (ATURAN BISNIS R11)
-- ============================================================================
DELIMITER $$

-- Validasi sebelum item pesanan masuk: tolak jika stok bahan baku tidak cukup
CREATE TRIGGER trg_order_detail_before_insert
BEFORE INSERT ON ORDER_DETAIL
FOR EACH ROW
BEGIN
    DECLARE v_insufficient INT DEFAULT 0;

    SELECT COUNT(*)
    INTO v_insufficient
    FROM SERVICE_MATERIAL sm
    JOIN INVENTORY i ON i.InventoryID = sm.InventoryID
    WHERE sm.ServiceID = NEW.ServiceID
      AND i.StockQty < (NEW.Quantity * sm.UsagePerUnit);

    IF v_insufficient > 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'R11 Violation: Stok bahan baku di INVENTORY tidak mencukupi untuk pesanan ini.';
    END IF;
END$$

-- Potong stok otomatis setelah item pesanan berhasil disimpan
CREATE TRIGGER trg_order_detail_after_insert
AFTER INSERT ON ORDER_DETAIL
FOR EACH ROW
BEGIN
    UPDATE INVENTORY i
    JOIN SERVICE_MATERIAL sm ON i.InventoryID = sm.InventoryID
    SET i.StockQty = i.StockQty - (NEW.Quantity * sm.UsagePerUnit)
    WHERE sm.ServiceID = NEW.ServiceID;
END$$

-- Kembalikan stok jika item pesanan dihapus (pembatalan/hapus transaksi)
CREATE TRIGGER trg_order_detail_after_delete
AFTER DELETE ON ORDER_DETAIL
FOR EACH ROW
BEGIN
    UPDATE INVENTORY i
    JOIN SERVICE_MATERIAL sm ON i.InventoryID = sm.InventoryID
    SET i.StockQty = i.StockQty + (OLD.Quantity * sm.UsagePerUnit)
    WHERE sm.ServiceID = OLD.ServiceID;
END$$

DELIMITER ;

-- ============================================================================
-- 3. SEED DATA (DATA CONTOH AWAL YANG KONSISTEN DENGAN REPORT I)
-- ============================================================================
START TRANSACTION;

-- 3.1 Seed CUSTOMER
INSERT INTO CUSTOMER (CustomerID, Name, HP, Address) VALUES
    ('CS01', 'Rico', '081234567', 'Gang Balbo'),
    ('CS02', 'Eza',  '087654321', 'Penimbangan'),
    ('CS03', 'Dika', '081999888', 'Jalan Ahmad Yani'),
    ('CS04', 'Anin', '085111222', NULL); -- Pelanggan terdaftar dengan 0 order (R3)

-- 3.2 Seed OPERATOR (Password menggunakan hash SHA-256)
INSERT INTO OPERATOR (OperatorID, OperatorName, Role, Password) VALUES
    ('OP01', 'Dewi',  'Admin',    SHA2('admin123', 256)),
    ('OP02', 'Dimas', 'Operator', SHA2('operator123', 256));

-- 3.3 Seed SERVICE_TYPE
INSERT INTO SERVICE_TYPE (Service_TypeID, TypeName) VALUES
    ('ST01', 'Cuci Kiloan'),
    ('ST02', 'Cuci Satuan'),
    ('ST03', 'Setrika');

-- 3.4 Seed SERVICE
INSERT INTO SERVICE (ServiceID, Service_TypeID, ServiceName, UnitType, BaseUnitPrice, EffectiveDate, IsActive) VALUES
    ('S01', 'ST01', 'Cuci Kiloan REG', 'kg',  7000.00,  '2026-10-01', 'Active'),
    ('S02', 'ST03', 'Setrika Saja',    'kg',  5000.00,  '2026-10-01', 'Active'),
    ('S03', 'ST01', 'Cuci Kiloan EXP', 'kg',  12000.00, '2026-10-01', 'Active'),
    ('S04', 'ST02', 'Cuci Sepatu',     'pcs', 20000.00, '2026-10-01', 'Active'),
    ('S05', 'ST02', 'Cuci Bed Cover',  'pcs', 25000.00, '2026-10-01', 'Active'); -- Belum pernah dipesan (R6)

-- 3.5 Seed INVENTORY
-- Catatan: Stok awal Rinso (25) dan Downy (28) akan otomatis terpotong oleh trigger
-- saat ORDER_DETAIL 001-006 dimasukkan (20 Rinso & 27 Downy terpakai -> sisa 5 & 1).
INSERT INTO INVENTORY (InventoryID, OperatorID, ItemName, StockQty, Unit, MinStock, UnitCost) VALUES
    ('101', 'OP02', 'Rinso',           25, 'bungkus', 5,  1000.00),
    ('102', 'OP02', 'Downy',           28, 'bungkus', 3,  500.00),
    ('103', 'OP01', 'Plastik Kemasan', 15, 'pcs',     20, 300.00),
    ('104', 'OP02', 'Parfum Laundry',  2,  'liter',   2,  15000.00);

-- 3.6 Seed SERVICE_MATERIAL (Takaran standar bahan per unit layanan, R11)
INSERT INTO SERVICE_MATERIAL (ServiceID, InventoryID, UsagePerUnit) VALUES
    ('S01', '101', 1), -- 1 kg Cuci Kiloan REG memakai 1 bungkus Rinso
    ('S01', '102', 1), -- 1 kg Cuci Kiloan REG memakai 1 bungkus Downy
    ('S02', '102', 1), -- 1 kg Setrika Saja memakai 1 bungkus Downy
    ('S03', '101', 1), -- 1 kg Cuci Kiloan EXP memakai 1 bungkus Rinso
    ('S03', '102', 1); -- 1 kg Cuci Kiloan EXP memakai 1 bungkus Downy

-- 3.7 Seed ORDER
INSERT INTO `ORDER` (OrderID, CustomerID, OperatorID, OrderDate, CompletionDate, WorkStatus, PaymentStatus, PaymentMethod) VALUES
    ('001', 'CS01', 'OP02', '2026-10-19 08:30:00', '2026-10-21 16:00:00', 'Picked Up',        'Paid',   'Cash'),
    ('002', 'CS02', 'OP02', '2026-10-19 10:15:00', NULL,                  'Ironed',           'Unpaid', NULL),
    ('003', 'CS01', 'OP02', '2026-10-20 09:00:00', '2026-10-20 17:30:00', 'Picked Up',        'Paid',   'Bank Transfer'),
    ('004', 'CS02', 'OP01', '2026-10-21 11:00:00', '2026-10-23 15:00:00', 'Ready for Pickup', 'Unpaid', NULL),
    ('005', 'CS03', 'OP02', '2026-10-22 14:20:00', NULL,                  'Washed',           'Paid',   'Cash'),
    ('006', 'CS01', 'OP01', '2026-10-23 09:45:00', NULL,                  'Received',         'Unpaid', NULL);

-- 3.8 Seed ORDER_DETAIL (Otomatis memicu trigger pemotongan stok INVENTORY)
INSERT INTO ORDER_DETAIL (OrderID, ServiceID, Quantity, UnitPriceCharged) VALUES
    ('001', 'S01', 3, 7000.00),
    ('001', 'S02', 3, 5000.00),
    ('002', 'S01', 5, 7000.00),
    ('003', 'S03', 2, 12000.00),
    ('004', 'S02', 4, 5000.00),
    ('004', 'S04', 1, 20000.00),
    ('005', 'S01', 4, 7000.00),
    ('006', 'S01', 6, 7000.00);

COMMIT;