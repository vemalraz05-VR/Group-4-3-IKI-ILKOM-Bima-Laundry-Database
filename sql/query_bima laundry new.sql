USE bima_laundry;

-- ============================================================================
-- BAGIAN A: QUERY DASAR (SELECT, WHERE, ORDER BY, DISTINCT, INNER JOIN)
-- ============================================================================

-- A1. Daftar pelanggan yang memiliki alamat terdaftar, diurutkan sesuai abjad
SELECT CustomerID, Name, HP, Address
FROM CUSTOMER
WHERE Address IS NOT NULL
ORDER BY Name ASC;

-- A2. Kombinasi status pengerjaan dan status pembayaran yang unik (DISTINCT)
SELECT DISTINCT WorkStatus, PaymentStatus
FROM `ORDER`
ORDER BY WorkStatus ASC;

-- A3. Katalog layanan aktif beserta kategorinya dengan tarif > Rp10.000
SELECT 
    s.ServiceID,
    st.TypeName AS KategoriLayanan,
    s.ServiceName,
    s.UnitType,
    s.BaseUnitPrice,
    s.EffectiveDate,
    s.IsActive
FROM SERVICE s
INNER JOIN SERVICE_TYPE st ON s.Service_TypeID = st.Service_TypeID
WHERE s.BaseUnitPrice > 10000 AND s.IsActive = 'Active'
ORDER BY s.BaseUnitPrice DESC;


-- ============================================================================
-- BAGIAN B: MANIPULASI DATA / CRUD (INSERT, UPDATE, DELETE)
-- ============================================================================

-- B1. INSERT: Mendaftarkan pelanggan baru
INSERT INTO CUSTOMER (CustomerID, Name, HP, Address)
VALUES ('CS05', 'Komang', '081333444', 'Jalan Ngurah Rai');

-- B2. UPDATE: Memajukan status cucian order '002' menjadi 'Ready for Pickup'
UPDATE `ORDER`
SET WorkStatus     = 'Ready for Pickup',
    CompletionDate = '2026-10-22 16:00:00'
WHERE OrderID = '002';

-- B3. UPDATE: Menyelesaikan pembayaran order '002' secara tunai
UPDATE `ORDER`
SET PaymentStatus = 'Paid',
    PaymentMethod = 'Cash'
WHERE OrderID = '002';

-- B4. DELETE: Menghapus pelanggan uji 'CS05' yang belum memiliki transaksi
DELETE FROM CUSTOMER
WHERE CustomerID = 'CS05';

-- (Opsional) Kembalikan order '002' ke status awal agar data seed tetap bersih untuk demo:
-- UPDATE `ORDER` SET WorkStatus = 'Washed', CompletionDate = NULL, PaymentStatus = 'Unpaid', PaymentMethod = NULL WHERE OrderID = '002';


-- ============================================================================
-- BAGIAN C: FUNGSI AGREGAT (COUNT, MIN, MAX, AVG) & LEFT OUTER JOIN
-- ============================================================================

-- C1. Ringkasan statistik tarif katalog layanan aktif
SELECT 
    COUNT(ServiceID)             AS TotalJenisLayanan,
    MIN(BaseUnitPrice)           AS TarifTermurah,
    MAX(BaseUnitPrice)           AS TarifTermahal,
    ROUND(AVG(BaseUnitPrice), 2) AS RataRataTarif
FROM SERVICE
WHERE IsActive = 'Active';

-- C2. LEFT OUTER JOIN: Mencari pelanggan terdaftar yang BELUM pernah memesan
SELECT 
    c.CustomerID,
    c.Name,
    c.HP,
    COUNT(o.OrderID) AS JumlahPesanan
FROM CUSTOMER c
LEFT JOIN `ORDER` o ON c.CustomerID = o.CustomerID
GROUP BY c.CustomerID, c.Name, c.HP
HAVING COUNT(o.OrderID) = 0;

-- C3. LEFT OUTER JOIN: Mencari layanan di katalog yang BELUM pernah dipesan
SELECT 
    s.ServiceID,
    st.TypeName AS Kategori,
    s.ServiceName,
    s.UnitType,
    s.BaseUnitPrice
FROM SERVICE s
INNER JOIN SERVICE_TYPE st ON s.Service_TypeID = st.Service_TypeID
LEFT JOIN ORDER_DETAIL od  ON s.ServiceID = od.ServiceID
WHERE od.OrderID IS NULL;


-- ============================================================================
-- BAGIAN D: 7 QUERY ANALITIS (TERINTEGRASI DENGAN VIEW & STORED FUNCTION)
-- ============================================================================

-- ANALITIS 1: Rincian Nota Digital & Total Tagihan via VIEW v_nota_lengkap (memuat fn_total_order)
SELECT 
    OrderID,
    DATE_FORMAT(OrderDate, '%Y-%m-%d %H:%i') AS WaktuMasuk,
    CustomerName AS NamaPelanggan,
    OperatorName AS KasirPenerima,
    TypeName AS Kategori,
    ServiceName AS JenisLayanan,
    CONCAT(Quantity, ' ', UnitType) AS Kuantitas,
    UnitPriceCharged AS HargaSatuanTerkunci,
    Subtotal AS SubtotalItem,
    TotalBill AS TotalTagihanOrder
FROM v_nota_lengkap
ORDER BY OrderID ASC, ServiceName ASC;

-- ANALITIS 2: Peringkat Layanan Paling Laris & Kontribusi Omzetnya
SELECT 
    s.ServiceID,
    st.TypeName AS Kategori,
    s.ServiceName,
    s.UnitType,
    COUNT(od.OrderID) AS FrekuensiDipesan,
    COALESCE(SUM(od.Quantity), 0) AS TotalKuantitasTerjual,
    COALESCE(SUM(od.Quantity * od.UnitPriceCharged), 0) AS TotalPendapatanLayanan
FROM SERVICE s
INNER JOIN SERVICE_TYPE st ON s.Service_TypeID = st.Service_TypeID
LEFT JOIN ORDER_DETAIL od  ON s.ServiceID      = od.ServiceID
GROUP BY s.ServiceID, st.TypeName, s.ServiceName, s.UnitType
ORDER BY TotalPendapatanLayanan DESC, FrekuensiDipesan DESC;

-- ANALITIS 3: Pendapatan per Kategori Layanan (SERVICE_TYPE)
SELECT 
    st.Service_TypeID,
    st.TypeName AS KategoriLayanan,
    COUNT(DISTINCT s.ServiceID) AS JumlahVarianLayanan,
    COUNT(od.OrderID) AS TotalItemTerjual,
    COALESCE(SUM(od.Quantity * od.UnitPriceCharged), 0) AS TotalOmzetKategori
FROM SERVICE_TYPE st
LEFT JOIN SERVICE s       ON st.Service_TypeID = s.Service_TypeID
LEFT JOIN ORDER_DETAIL od ON s.ServiceID       = od.ServiceID
GROUP BY st.Service_TypeID, st.TypeName
ORDER BY TotalOmzetKategori DESC;

-- ANALITIS 4: Pelacakan Cucian Belum Diambil & Tagihan Belum Lunas menggunakan fn_total_order()
SELECT 
    o.OrderID,
    c.Name AS NamaPelanggan,
    c.HP AS NomorWhatsApp,
    o.OrderDate AS TanggalMasuk,
    o.WorkStatus AS StatusCucian,
    o.PaymentStatus AS StatusBayar,
    fn_total_order(o.OrderID) AS TotalTagihan
FROM `ORDER` o
INNER JOIN CUSTOMER c ON o.CustomerID = c.CustomerID
WHERE o.WorkStatus <> 'Picked Up' OR o.PaymentStatus = 'Unpaid'
ORDER BY o.OrderDate ASC;

-- ANALITIS 5: Peringatan Bahan Baku Kritis & Total Konsumsi via VIEW v_stok_inventaris
SELECT 
    InventoryID,
    ItemName AS NamaBahan,
    StockQty AS StokTersisa,
    MinStock AS BatasMinimum,
    Unit AS Satuan,
    OperatorName AS PenanggungJawab,
    TotalUsedInOrders AS TotalTerpakaiDiOrder,
    StockStatus AS StatusStok
FROM v_stok_inventaris
ORDER BY (StockQty - MinStock) ASC, ItemName ASC;

-- ANALITIS 6: Analisis Pelanggan Loyal (Total Belanja >= Rp50.000 menggunakan GROUP BY & HAVING)
SELECT 
    c.CustomerID,
    c.Name AS NamaPelanggan,
    c.HP,
    COUNT(DISTINCT o.OrderID) AS TotalTransaksi,
    SUM(od.Quantity * od.UnitPriceCharged) AS TotalBelanja,
    ROUND(SUM(od.Quantity * od.UnitPriceCharged) / COUNT(DISTINCT o.OrderID), 2) AS RataRataPerOrder
FROM CUSTOMER c
INNER JOIN `ORDER` o       ON c.CustomerID = o.CustomerID
INNER JOIN ORDER_DETAIL od ON o.OrderID    = od.OrderID
GROUP BY c.CustomerID, c.Name, c.HP
HAVING SUM(od.Quantity * od.UnitPriceCharged) >= 50000
ORDER BY TotalBelanja DESC;

-- ANALITIS 7: Laporan Kinerja Staf/Operator
SELECT 
    op.OperatorID,
    op.OperatorName AS NamaStaf,
    op.Role AS Jabatan,
    COUNT(DISTINCT o.OrderID) AS JumlahOrderDitangani,
    COALESCE(SUM(od.Quantity * od.UnitPriceCharged), 0) AS TotalNilaiTransaksi
FROM OPERATOR op
LEFT JOIN `ORDER` o       ON op.OperatorID = o.OperatorID
LEFT JOIN ORDER_DETAIL od ON o.OrderID     = od.OrderID
GROUP BY op.OperatorID, op.OperatorName, op.Role
ORDER BY JumlahOrderDitangani DESC, TotalNilaiTransaksi DESC;


-- ============================================================================
-- BAGIAN E: VERIFIKASI OBJEK LANJUTAN (FUNCTION, VIEW, INDEX, & TRIGGER)
-- ============================================================================

-- E1. Pemanggilan langsung Stored Function fn_total_order()
SELECT 
    OrderID,
    CustomerID,
    WorkStatus,
    PaymentStatus,
    fn_total_order(OrderID) AS TotalTagihanDinamis
FROM `ORDER`
ORDER BY OrderID ASC;

-- E2. Verifikasi penggunaan Secondary Index (idx_customer_search & idx_order_status_date)
EXPLAIN SELECT CustomerID, Name, HP 
FROM CUSTOMER 
WHERE Name = 'Rico';

EXPLAIN SELECT OrderID, CustomerID, OrderDate 
FROM `ORDER` 
WHERE WorkStatus = 'Received' AND PaymentStatus = 'Unpaid';

-- E3. Pengujian Trigger Stok Otomatis (BEFORE INSERT, AFTER INSERT, AFTER DELETE)
-- Langkah 1: Cek stok awal Rinso (101) dan Downy (102)
SELECT InventoryID, ItemName, StockQty, MinStock, Unit FROM INVENTORY WHERE InventoryID IN ('101', '102');

-- Langkah 2: Buat order uji '007' (1 kg S01 -> memotong 1 Rinso & 1 Downy lewat trg_order_detail_after_insert)
INSERT INTO `ORDER` (OrderID, CustomerID, OperatorID, OrderDate, WorkStatus, PaymentStatus, PaymentMethod)
VALUES ('007', 'CS01', 'OP01', NOW(), 'Received', 'Paid', 'Cash');

INSERT INTO ORDER_DETAIL (OrderID, ServiceID, Quantity, UnitPriceCharged)
VALUES ('007', 'S01', 1, 7000.00);

SELECT InventoryID, ItemName, StockQty, MinStock, Unit FROM INVENTORY WHERE InventoryID IN ('101', '102');

-- Langkah 3: Hapus order uji '007' (trg_order_detail_after_delete otomatis mengembalikan stok ke kondisi semula)
DELETE FROM ORDER_DETAIL WHERE OrderID = '007';
DELETE FROM `ORDER` WHERE OrderID = '007';

SELECT InventoryID, ItemName, StockQty, MinStock, Unit FROM INVENTORY WHERE InventoryID IN ('101', '102');