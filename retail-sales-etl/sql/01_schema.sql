CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id VARCHAR(50) PRIMARY KEY,
    customer_name VARCHAR(150) NOT NULL,
    email VARCHAR(150),
    country VARCHAR(100) NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dim_product (
    product_id VARCHAR(50) PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS fact_sales (
    order_item_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    customer_id VARCHAR(50) NOT NULL REFERENCES dim_customer(customer_id),
    product_id VARCHAR(50) NOT NULL REFERENCES dim_product(product_id),
    order_date DATE NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_fact_sales_order_date ON fact_sales(order_date);
CREATE INDEX IF NOT EXISTS idx_fact_sales_customer_id ON fact_sales(customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_product_id ON fact_sales(product_id);

CREATE TABLE IF NOT EXISTS stg_retail_sales (
    order_item_id VARCHAR(64),
    order_id VARCHAR(64),
    customer_id VARCHAR(50),
    customer_name VARCHAR(150),
    email VARCHAR(150),
    country VARCHAR(100),
    product_id VARCHAR(50),
    product_name VARCHAR(200),
    category VARCHAR(100),
    order_date DATE,
    quantity INTEGER,
    unit_price NUMERIC(12, 2),
    total_amount NUMERIC(14, 2)
);

CREATE TABLE IF NOT EXISTS etl_run_logs (
    run_id SERIAL PRIMARY KEY,
    source_file VARCHAR(255) NOT NULL,
    input_rows INTEGER NOT NULL,
    quarantined_rows INTEGER NOT NULL,
    deduped_rows INTEGER NOT NULL,
    loaded_rows INTEGER NOT NULL,
    status VARCHAR(32) NOT NULL,
    ran_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
