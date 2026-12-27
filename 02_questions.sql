-- Q1 Delivered orders after cleaning
SELECT count(*) AS delivered_orders FROM orders;
-- Q2 Net GMV by city since launch
SELECT city, round(sum(gmv-refunded),2) AS net_gmv FROM orders WHERE post GROUP BY city ORDER BY net_gmv DESC;
-- Q3 Night share of orders since launch
SELECT round(100*avg(night::INT),2) AS night_share_pct FROM orders WHERE post;
-- Q4 AOV night vs day since launch
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS period, round(avg(gmv),2) AS aov FROM orders WHERE post GROUP BY 1 ORDER BY 1 DESC;
-- Q5 On-time % night vs day since launch
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS period, round(100*avg(on_time),2) AS on_time_pct FROM orders WHERE post GROUP BY 1 ORDER BY 1 DESC;
-- Q6 Contribution margin per order since launch (all store-nights charged)
SELECT period, round((rev - (CASE WHEN period='night' THEN (SELECT sum(cost) FROM store_nights) ELSE 0 END))/n,2) AS cm_per_order
FROM (SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS period, sum(net_rev-rider-packaging) rev, count(*) n FROM orders WHERE post GROUP BY 1) ORDER BY 1 DESC;
-- Q7 City with most negative margin per night order
WITH o AS (SELECT city, sum(net_rev-rider-packaging) v, count(*) n FROM orders WHERE post AND night GROUP BY city),
     s AS (SELECT city, sum(cost) c FROM store_nights GROUP BY city)
SELECT city, round((v-c)/n,2) AS cm_per_night_order FROM o JOIN s USING (city) ORDER BY 2;
-- Q8 Night repeat rate
SELECT round(100*avg((n>=2)::INT),2) AS night_repeat_pct, count(*) AS night_customers
FROM (SELECT customer_id, count(*) n FROM orders WHERE post AND night GROUP BY 1);
-- Q9 Refund rate night vs day since launch
SELECT CASE WHEN night THEN 'night' ELSE 'day' END AS period, round(100*sum(refunded)/sum(gmv),3) AS refund_rate_pct FROM orders WHERE post GROUP BY 1 ORDER BY 1 DESC;
-- Q10 Duplicate rows removed (all statuses, test rows included)
SELECT (SELECT count(*) FROM typed)-(SELECT count(*) FROM dedup) AS duplicate_rows;
-- Q11 Raw rows stamped in UTC
SELECT count(*) AS utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12 Night orders per assigned user since launch
WITH u AS (SELECT experiment_group g, count(*) users FROM expt GROUP BY 1),
     o AS (SELECT grp g, count(*) orders FROM orders WHERE post AND night GROUP BY 1),
     r AS (SELECT g, users, orders, orders*1.0/users AS per_user FROM u JOIN o USING (g))
SELECT g AS experiment_group, users, orders, round(per_user,4) AS night_orders_per_user,
  round(100*(per_user/(SELECT per_user FROM r WHERE g='control')-1),2) AS lift_pct FROM r ORDER BY g;
