-- 1. Create and select test database
CREATE DATABASE IF NOT EXISTS agent_test_db;
USE agent_test_db;

-- Drop tables if re-running (reverse order for FK safety)
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

-- 2. Customers Table
CREATE TABLE customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) UNIQUE NOT NULL,
    country CHAR(2) NOT NULL,              -- ISO 2-letter code: IN, US, UK, DE
    segment ENUM('FREE', 'PRO', 'ENTERPRISE') NOT NULL DEFAULT 'FREE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Products Table
CREATE TABLE products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    product_name VARCHAR(120) NOT NULL,
    category VARCHAR(50) NOT NULL,
    price_cents INT NOT NULL,              -- Stored in cents (divide by 100 for USD)
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

-- 4. Orders Table
CREATE TABLE orders (
    order_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    total_cents INT NOT NULL,
    order_status ENUM('PENDING', 'COMPLETED', 'CANCELLED', 'REFUNDED') NOT NULL,
    order_date DATETIME NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

-- 5. Payments Table
CREATE TABLE payments (
    payment_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    amount_cents INT NOT NULL,
    payment_method ENUM('CARD', 'UPI', 'BANK_TRANSFER', 'WALLET') NOT NULL,
    payment_status ENUM('PAID', 'FAILED', 'PENDING', 'REFUNDED') NOT NULL,
    paid_at DATETIME NULL,                 -- NULL if payment failed or is still pending
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);

-- ============================================================
-- INSERT SYNTHETIC DATA
-- ============================================================

INSERT INTO customers (full_name, email, country, segment, created_at) VALUES
('Aarav Patel',      'aarav.patel@example.com',      'IN', 'ENTERPRISE', '2026-01-12 09:15:00'),
('Maya Sharma',      'maya.sharma@example.com',      'IN', 'PRO',        '2026-02-03 14:20:00'),
('Liam Carter',      'liam.carter@example.com',      'US', 'ENTERPRISE', '2026-02-18 11:05:00'),
('Sofia Lindqvist',  'sofia.l@example.com',          'DE', 'PRO',        '2026-03-07 16:45:00'),
('Noah Bennett',     'noah.bennett@example.com',     'UK', 'FREE',       '2026-04-21 08:30:00'),
('Diya Nair',        'diya.nair@example.com',        'IN', 'PRO',        '2026-05-11 12:10:00'),
('Ethan Brooks',     'ethan.brooks@example.com',     'US', 'FREE',       '2026-06-19 17:55:00'),
('Ananya Verma',     'ananya.verma@example.com',     'IN', 'ENTERPRISE', '2026-07-02 10:00:00'),
('Lucas Meyer',      'lucas.meyer@example.com',      'DE', 'FREE',       '2026-08-14 15:40:00'),
('Olivia Grant',     'olivia.grant@example.com',     'UK', 'PRO',        '2026-09-28 13:25:00');

INSERT INTO products (product_name, category, price_cents, is_active) VALUES
('Starter Plan (Monthly)',     'Subscription',  2900, TRUE),
('Pro Plan (Monthly)',         'Subscription',  9900, TRUE),
('Enterprise Annual License',  'Subscription', 120000, TRUE),
('Extra Storage Pack (100GB)', 'Add-on',        1500, TRUE),
('Legacy Analytics Module',    'Add-on',        4900, FALSE);

INSERT INTO orders (customer_id, product_id, quantity, total_cents, order_status, order_date) VALUES
(1, 3, 1, 120000, 'COMPLETED', '2026-08-05 10:12:00'),
(1, 4, 2,   3000, 'COMPLETED', '2026-09-10 11:30:00'),
(2, 2, 1,   9900, 'COMPLETED', '2026-09-15 14:00:00'),
(2, 4, 1,   1500, 'REFUNDED',  '2026-10-01 09:45:00'),
(3, 3, 2, 240000, 'COMPLETED', '2026-10-04 16:20:00'),
(4, 2, 1,   9900, 'PENDING',   '2026-10-18 12:15:00'),
(5, 1, 1,   2900, 'CANCELLED', '2026-10-22 18:05:00'),
(6, 2, 1,   9900, 'COMPLETED', '2026-11-02 09:50:00'),
(6, 5, 1,   4900, 'COMPLETED', '2026-11-05 15:10:00'),
(7, 1, 1,   2900, 'PENDING',   '2026-11-12 10:35:00'),
(8, 3, 1, 120000, 'COMPLETED', '2026-11-19 13:45:00'),
(8, 4, 3,   4500, 'COMPLETED', '2026-11-25 17:00:00'),
(9, 1, 1,   2900, 'COMPLETED', '2026-12-01 11:20:00'),
(10, 2, 1,  9900, 'COMPLETED', '2026-12-05 14:55:00'),
(3, 4, 5,   7500, 'COMPLETED', '2026-12-10 09:10:00');

INSERT INTO payments (order_id, amount_cents, payment_method, payment_status, paid_at) VALUES
(1,  120000, 'BANK_TRANSFER', 'PAID',     '2026-08-05 10:20:00'),
(2,    3000, 'CARD',          'PAID',     '2026-09-10 11:32:00'),
(3,    9900, 'UPI',           'PAID',     '2026-09-15 14:02:00'),
(4,    1500, 'UPI',           'REFUNDED', '2026-10-01 10:00:00'),
(5,  240000, 'BANK_TRANSFER', 'PAID',     '2026-10-04 16:40:00'),
(6,    9900, 'CARD',          'FAILED',   NULL),
(7,    2900, 'WALLET',        'FAILED',   NULL),
(8,    9900, 'UPI',           'PAID',     '2026-11-02 09:52:00'),
(9,    4900, 'CARD',          'PAID',     '2026-11-05 15:12:00'),
(10,   2900, 'CARD',          'PENDING',  NULL),
(11, 120000, 'BANK_TRANSFER', 'PAID',     '2026-11-19 14:00:00'),
(12,   4500, 'UPI',           'PAID',     '2026-11-25 17:01:00'),
(13,   2900, 'WALLET',        'PAID',     '2026-12-01 11:22:00'),
(14,   9900, 'CARD',          'PAID',     '2026-12-05 14:57:00'),
(15,   7500, 'CARD',          'PAID',     '2026-12-10 09:11:00');