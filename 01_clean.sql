CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('raw/orders.csv', header=true, all_varchar=true);
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('raw/stores.csv', header=true);
CREATE OR REPLACE TABLE rider AS SELECT * FROM read_csv('raw/cost_rider_by_hour.csv', header=true);
CREATE OR REPLACE TABLE expt AS SELECT * FROM read_csv('raw/experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('raw/customers.csv', header=true);
-- types, IST (legacy_pos is stamped in UTC, suffix Z), city aliases, refund link
CREATE OR REPLACE TABLE typed AS SELECT
  order_id, regexp_replace(order_id,'-R$','') AS base_id, customer_id, store_id, rider_id,
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
       WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru' WHEN 'bengaluru' THEN 'Bengaluru'
       WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
       WHEN 'hyd' THEN 'Hyderabad' WHEN 'hyderabad' THEN 'Hyderabad' END AS city,
  CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP)
    + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts_ist,
  source_system, status, CAST(gmv AS DOUBLE) gmv, CAST(discount AS DOUBLE) discount,
  CAST(delivery_fee AS DOUBLE) delivery_fee, promo_code, CAST(promised_minutes AS DOUBLE) promised,
  CAST(delivered_minutes AS DOUBLE) delivered, lower(is_test)='true' AS is_test
FROM raw;
-- one row per order_id (keep the app copy when both systems have it)
CREATE OR REPLACE TABLE dedup AS SELECT * FROM typed
  QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system, ts_ist)=1;
CREATE OR REPLACE TABLE refunds AS SELECT base_id AS order_id, -sum(gmv) AS refunded
  FROM dedup WHERE status='REFUNDED' AND NOT is_test GROUP BY 1;
-- clean delivered orders; refunds, night flag and launch flag follow the ORIGINAL order time
CREATE OR REPLACE TABLE orders AS SELECT d.order_id, d.customer_id, d.store_id, d.city, d.ts_ist,
  hour(d.ts_ist) AS hr, hour(d.ts_ist)<4 AS night, d.ts_ist>=TIMESTAMP '2026-09-28' AS post,
  CAST(date_trunc('week', d.ts_ist) AS DATE) AS wk, e.experiment_group AS grp,
  d.gmv, d.discount, d.delivery_fee, d.promo_code, coalesce(r.refunded,0) AS refunded,
  (d.delivered<=d.promised)::INT AS on_time,
  0.22*(d.gmv-d.discount)+d.delivery_fee AS net_rev, rc.rider_cost_per_order AS rider, 7.0 AS packaging
FROM dedup d JOIN rider rc ON rc.hour=hour(d.ts_ist)
LEFT JOIN refunds r ON r.order_id=d.order_id LEFT JOIN expt e USING (customer_id)
WHERE d.status='DELIVERED' AND NOT d.is_test;
-- night store cost: every night-enabled store, every night since launch, orders or not
CREATE OR REPLACE TABLE store_nights AS SELECT s.store_id, s.city, n.night_date, 2300.0 AS cost
FROM stores s CROSS JOIN (SELECT CAST(x AS DATE) night_date FROM range(TIMESTAMP '2026-09-28',
  (SELECT max(ts_ist) FROM orders), INTERVAL 1 DAY) t(x)) n WHERE s.night_enabled;
-- spread city-week store cost over that city-week's night orders, so any filter adds up
CREATE OR REPLACE TABLE fact AS
WITH c AS (SELECT city, CAST(date_trunc('week',night_date) AS DATE) wk, sum(cost) cost FROM store_nights GROUP BY ALL),
     n AS (SELECT city, wk, count(*) n FROM orders WHERE night AND post GROUP BY ALL)
SELECT o.*, CASE WHEN o.night AND o.post THEN c.cost/n.n ELSE 0 END AS store_cost,
  o.net_rev-o.rider-o.packaging-CASE WHEN o.night AND o.post THEN c.cost/n.n ELSE 0 END AS cm
FROM orders o LEFT JOIN c USING (city,wk) LEFT JOIN n USING (city,wk);
