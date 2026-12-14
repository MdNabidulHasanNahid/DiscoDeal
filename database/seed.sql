-- =====================================================================
-- DiscoDeal - sample data.  Run AFTER schema.sql
-- Login accounts:  admin@discodeal.com / Admin@12345
--                  user@discodeal.com  / User@12345
-- Change these passwords after your first login.
-- =====================================================================
USE discodeal;

-- users (passwords are bcrypt hashes) ------------------------------------
INSERT INTO users (full_name, email, password_hash, role) VALUES
('DiscoDeal Admin', 'admin@discodeal.com', '$2b$12$irLv72F3U9mRxCifMJhpK.TsbcglTyDU5PYo6GrCOq3I3vnDtbrh.', 'admin'),
('Sample User',     'user@discodeal.com',  '$2b$12$kD7IY7geAMAWCRuwiyXul.m6fRJRnj8mbvm6zvg94l6eKVykKw9uG', 'user');

-- categories --------------------------------------------------------------
INSERT INTO categories (name, slug, icon) VALUES
('Fashion',       'fashion',       'fa-solid fa-shirt'),
('Electronics',   'electronics',   'fa-solid fa-laptop'),
('Food & Dining', 'food-dining',   'fa-solid fa-utensils'),
('Beauty',        'beauty',        'fa-solid fa-spray-can-sparkles'),
('Grocery',       'grocery',       'fa-solid fa-basket-shopping'),
('Travel',        'travel',        'fa-solid fa-plane'),
('Home & Living', 'home-living',   'fa-solid fa-house');

-- shops (category looked up by name, so ids never need to be guessed) ------
INSERT INTO shops (name, slug, category_id, description, website_url)
SELECT s.name, s.slug, c.id, s.descr, s.url FROM (
  SELECT 'Aarong'   AS name, 'aarong'   AS slug, 'Fashion'       AS cat, 'Bangladeshi lifestyle brand for clothing and crafts.'      AS descr, 'https://www.aarong.com'    AS url UNION ALL
  SELECT 'Bata',     'bata',     'Fashion',       'Footwear for the whole family.',                              'https://www.bata.com' UNION ALL
  SELECT 'Nike',     'nike',     'Fashion',       'Sportswear and footwear.',                                    'https://www.nike.com' UNION ALL
  SELECT 'Samsung',  'samsung',  'Electronics',   'Phones, TVs and home appliances.',                            'https://www.samsung.com' UNION ALL
  SELECT 'Apple',    'apple',    'Electronics',   'iPhone, Mac, iPad and accessories.',                          'https://www.apple.com' UNION ALL
  SELECT 'KFC',      'kfc',      'Food & Dining', 'Fried chicken, burgers and meal combos.',                     'https://www.kfc.com' UNION ALL
  SELECT 'Pizza Hut','pizza-hut','Food & Dining', 'Pizza, pasta and sides, dine-in or delivery.',                'https://www.pizzahut.com' UNION ALL
  SELECT 'Sephora',  'sephora',  'Beauty',        'Makeup, skincare and fragrance.',                             'https://www.sephora.com' UNION ALL
  SELECT 'Daraz',    'daraz',    'Grocery',       'Online marketplace with daily essentials.',                   'https://www.daraz.com.bd' UNION ALL
  SELECT 'US-Bangla Airlines','us-bangla-airlines','Travel','Domestic and international flights.',               'https://usbair.com' UNION ALL
  SELECT 'Otobi',    'otobi',    'Home & Living', 'Furniture and home furnishing.',                              'https://www.otobi.com'
) s JOIN categories c ON c.name = s.cat;

-- discounts (dates are relative to today, so they are always "active"
-- except the last two rows, which are expired on purpose for testing) ------
INSERT INTO discounts
 (shop_id, category_id, title, description, discount_percent, original_price, discounted_price,
  coupon_code, deal_type, availability, start_date, expiry_date, terms, source_url, is_published, views_count, created_by)
SELECT sh.id, sh.category_id, d.title, d.descr, d.pct, d.orig, d.disc, d.code, d.dtype, d.avail,
       CURDATE() - INTERVAL d.start_ago DAY, CURDATE() + INTERVAL d.ends_in DAY,
       d.terms, sh.website_url, 1, d.views, 1
FROM (
  SELECT 'Aarong'    AS shop, 'Up to 20% on selected styles' AS title, 'Save on kurtas, sarees and panjabis in the seasonal collection.' AS descr, 20 AS pct, 6250.00 AS orig, 5000.00 AS disc, 'AARONG20' AS code, 'coupon' AS dtype, 'both' AS avail, 3 AS start_ago, 3 AS ends_in, 'Selected styles only. Cannot be combined with other offers.' AS terms, 120 AS views UNION ALL
  SELECT 'Samsung',  'Up to 30% off electronics',      'Discounts on selected phones, TVs and appliances.',                         30, 5000.00, 3500.00, NULL,       'sale',          'online',   2, 5, 'While stock lasts. Warranty as per Samsung policy.', 210 UNION ALL
  SELECT 'Daraz',    'Free delivery on essentials',    'Free delivery on grocery and daily essentials above a minimum order.',      0,  NULL,    500.00,  'FREESHIP', 'free_delivery', 'online',   1, 0, 'Minimum order value applies. Today only.',            95  UNION ALL
  SELECT 'KFC',      'Buy 1 Get 1 on selected meals',  'Get a second selected meal free when you buy the first.',                   50, 700.00,  350.00,  NULL,       'sale',          'in_store', 1, 2, 'Dine-in and takeaway. Selected outlets.',            180 UNION ALL
  SELECT 'Nike',     'Flat 30% off footwear',          'Running and lifestyle shoes at 30% off.',                                   30, 4800.00, 3360.00, NULL,       'sale',          'both',     4, 7, 'Selected sizes and colors.',                         160 UNION ALL
  SELECT 'Pizza Hut','30% off on large pizzas',        'Take 30% off any large pizza, including new flavors.',                      30, 1400.00, 980.00,  'PIZZA30',  'coupon',        'both',     2, 0, 'Valid today on large pizzas only.',                  140 UNION ALL
  SELECT 'Sephora',  'Beauty bundle savings',          'Skincare and makeup bundles with up to 25% cashback.',                      25, 3000.00, 2250.00, NULL,       'cashback',      'online',   5, 4, 'Cashback is credited within 7 days.',                110 UNION ALL
  SELECT 'Bata',     'Flat 40% off footwear',          'Mid-season sale on formal and casual footwear.',                            40, 4000.00, 2400.00, NULL,       'sale',          'both',     3, 6, 'Excludes new arrivals.',                              150 UNION ALL
  SELECT 'Apple',    '15% off accessories',            'Cases, chargers and cables for a limited period.',                          15, 2000.00, 1700.00, NULL,       'sale',          'online',   6, 12,'Online store only.',                                  70  UNION ALL
  SELECT 'US-Bangla Airlines','20% off domestic flights','Save on selected domestic routes when booked online.',                    20, 8000.00, 6400.00, 'FLY20',    'coupon',        'online',   2, 20,'Subject to seat availability.',                       60  UNION ALL
  SELECT 'Otobi',    '25% off living room furniture',  'Sofas, tables and shelves at a discount.',                                  25, 60000.00,45000.00,NULL,       'sale',          'in_store', 5, 15,'Showroom purchase only.',                             45  UNION ALL
  SELECT 'Aarong',   'Winter shawl sale (expired)',    'Past offer kept for testing the expired list.',                             15, 3000.00, 2550.00, NULL,       'sale',          'both',     30,-5,'Offer ended.',                                        20  UNION ALL
  SELECT 'KFC',      'Family bucket deal (expired)',   'Past offer kept for testing the expired list.',                             20, 1500.00, 1200.00, 'KFAM20',   'coupon',        'both',     20,-2,'Offer ended.',                                        15
) d JOIN shops sh ON sh.name = d.shop;

-- a few favorites and submissions for the sample user ----------------------
INSERT INTO favorites (user_id, discount_id)
SELECT 2, id FROM discounts WHERE title IN ('Up to 30% off electronics', 'Flat 30% off footwear');

INSERT INTO deal_submissions
 (user_id, shop_name, title, category_id, discount_percent, original_price, discounted_price, coupon_code, description, start_date, expiry_date, source_url, status)
SELECT 2, 'Daraz', '10% off kitchen appliances', c.id, 10, 3000.00, 2700.00, 'KITCHEN10',
       'Seen on the Daraz home page this week.', CURDATE(), CURDATE() + INTERVAL 10 DAY, 'https://www.daraz.com.bd', 'pending'
FROM categories c WHERE c.name = 'Home & Living';

-- Demo shop for auto-fetch: its "website" is a sample page inside this project
-- (http://localhost:8000/demo-shop/offers.html). Open Manage Shops > Auto-fetch > Fetch now to try it.
INSERT INTO shops (name, slug, category_id, description, website_url)
SELECT 'Demo Fashion House', 'demo-fashion-house', c.id, 'Sample shop used to show how DiscoDeal fetches deals automatically.',
       'http://localhost:8000/demo-shop/offers.html'
FROM categories c WHERE c.name = 'Fashion';

INSERT INTO shop_scrapers (shop_id, list_url, item_selector, title_selector, price_selector, old_price_selector,
                           percent_selector, link_selector, coupon_selector, default_days, min_percent, auto_publish, is_enabled, interval_hours)
SELECT s.id, 'http://localhost:8000/demo-shop/offers.html', '.product-card', '.product-name', '.price-now', '.price-was',
       '.badge-off', 'a.product-link', '.coupon', 7, 5, 1, 0, 12
FROM shops s WHERE s.slug = 'demo-fashion-house';
