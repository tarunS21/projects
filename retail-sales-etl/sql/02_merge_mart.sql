INSERT INTO dim_customer (customer_id, customer_name, email, country)
SELECT DISTINCT ON (customer_id)
    customer_id,
    COALESCE(NULLIF(customer_name, ''), 'Unknown'),
    NULLIF(email, ''),
    COALESCE(NULLIF(country, ''), 'Unknown')
FROM stg_retail_sales
ORDER BY customer_id, order_date DESC
ON CONFLICT (customer_id) DO UPDATE SET
    customer_name = EXCLUDED.customer_name,
    email = COALESCE(EXCLUDED.email, dim_customer.email),
    country = EXCLUDED.country,
    updated_at = CURRENT_TIMESTAMP;

INSERT INTO dim_product (product_id, product_name, category, unit_price)
SELECT DISTINCT ON (product_id)
    product_id,
    COALESCE(NULLIF(product_name, ''), 'Unknown Product'),
    COALESCE(NULLIF(category, ''), 'Uncategorized'),
    unit_price
FROM stg_retail_sales
ORDER BY product_id, order_date DESC
ON CONFLICT (product_id) DO UPDATE SET
    product_name = EXCLUDED.product_name,
    category = EXCLUDED.category,
    unit_price = EXCLUDED.unit_price,
    updated_at = CURRENT_TIMESTAMP;

INSERT INTO fact_sales (
    order_item_id, order_id, customer_id, product_id,
    order_date, quantity, unit_price, total_amount
)
SELECT
    s.order_item_id, s.order_id, c.customer_id, p.product_id,
    s.order_date, s.quantity, s.unit_price, s.total_amount
FROM stg_retail_sales s
JOIN dim_customer c ON s.customer_id = c.customer_id
JOIN dim_product p ON s.product_id = p.product_id
ON CONFLICT (order_item_id) DO UPDATE SET
    order_id = EXCLUDED.order_id,
    customer_id = EXCLUDED.customer_id,
    product_id = EXCLUDED.product_id,
    order_date = EXCLUDED.order_date,
    quantity = EXCLUDED.quantity,
    unit_price = EXCLUDED.unit_price,
    total_amount = EXCLUDED.total_amount,
    loaded_at = CURRENT_TIMESTAMP;
