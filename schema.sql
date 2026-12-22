CREATE TABLE customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) UNIQUE NOT NULL,
    country CHAR(2) NOT NULL,              -- ISO 2-letter code: IN, US, UK, DE
    segment ENUM('FREE', 'PRO', 'ENTERPRISE') NOT NULL DEFAULT 'FREE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    product_name VARCHAR(120) NOT NULL,
    category VARCHAR(50) NOT NULL,
    price_cents INT NOT NULL,              -- Stored in cents (divide by 100 for USD)
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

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

CREATE TABLE payments (
    payment_id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    amount_cents INT NOT NULL,
    payment_method ENUM('CARD', 'UPI', 'BANK_TRANSFER', 'WALLET') NOT NULL,
    payment_status ENUM('PAID', 'FAILED', 'PENDING', 'REFUNDED') NOT NULL,
    paid_at DATETIME NULL,                 -- NULL if payment failed or is still pending
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
