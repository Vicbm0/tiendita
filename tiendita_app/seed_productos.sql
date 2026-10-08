-- =========================================================
-- Datos iniciales de Productos
-- =========================================================
INSERT INTO productos (SKU, Nombre, Precio, Marca) VALUES 
('P00001', 'Papas Sabritas Original 170g', 45.00, 'Sabritas'),
('P00002', 'Ruffles Queso 120g', 40.00, 'Sabritas'),
('P00003', 'Doritos Nacho 146g', 42.00, 'Sabritas'),
('P00004', 'Cheetos Torciditos 150g', 38.00, 'Sabritas'),
('P00005', 'Pan Blanco Bimbo Grande', 48.00, 'Bimbo'),
('P00006', 'Medias Noches Bimbo 8pz', 35.00, 'Bimbo'),
('P00007', 'Donas Espolvoreadas Bimbo', 22.00, 'Bimbo'),
('P00008', 'Galletas Emperador Chocolate', 18.00, 'Gamesa'),
('P00009', 'Galletas Chokis 84g', 19.00, 'Gamesa'),
('P00010', 'Galletas Marias 170g', 15.00, 'Gamesa'),
('P00011', 'Gansito Marinela', 20.00, 'Marinela'),
('P00012', 'Pingüinos Marinela 2pz', 22.00, 'Marinela'),
('P00013', 'Choco Roles Marinela', 21.00, 'Marinela'),
('P00014', 'Coca-Cola Regular 600ml', 18.00, 'Coca-Cola'),
('P00015', 'Coca-Cola Sin Azúcar 600ml', 18.00, 'Coca-Cola'),
('P00016', 'Sprite 600ml', 17.00, 'Coca-Cola'),
('P00017', 'Leche Lala Entera 1L', 26.00, 'Lala'),
('P00018', 'Leche Lala Deslactosada 1L', 28.00, 'Lala'),
('P00019', 'Takis Fuego 120g', 25.00, 'Barcel'),
('P00020', 'Chips Fuego 170g', 45.00, 'Barcel');

-- =========================================================
-- Datos iniciales de Inventario
-- =========================================================
INSERT INTO inventario (SKU, Cantidad) VALUES 
('P00001', 50),
('P00002', 35),
('P00003', 40),
('P00004', 60),
('P00005', 20),
('P00006', 15),
('P00007', 25),
('P00008', 30),
('P00009', 30),
('P00010', 45),
('P00011', 25),
('P00012', 20),
('P00013', 20),
('P00014', 100),
('P00015', 50),
('P00016', 40),
('P00017', 30),
('P00018', 35),
('P00019', 40),
('P00020', 25);
