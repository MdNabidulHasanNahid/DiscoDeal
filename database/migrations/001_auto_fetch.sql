-- Upgrade an EXISTING DiscoDeal database to support auto-fetch (only needed if you set up
-- the database before this feature was added). New setups get this from schema.sql.
-- Run it once in MySQL Workbench, or:  python scripts\setup_database.py  (rebuilds everything)
USE discodeal;

ALTER TABLE discounts
  ADD COLUMN external_key VARCHAR(64) DEFAULT NULL AFTER source_url,
  ADD UNIQUE KEY uq_discounts_shop_external (shop_id, external_key);

CREATE TABLE shop_scrapers (
  id                 INT UNSIGNED NOT NULL AUTO_INCREMENT,
  shop_id            INT UNSIGNED NOT NULL,
  list_url           VARCHAR(500) NOT NULL,           -- the shop's offers/sale page
  item_selector      VARCHAR(200) NOT NULL,           -- CSS selector of one product box
  title_selector     VARCHAR(200) NOT NULL,
  price_selector     VARCHAR(200) DEFAULT NULL,
  old_price_selector VARCHAR(200) DEFAULT NULL,
  percent_selector   VARCHAR(200) DEFAULT NULL,
  link_selector      VARCHAR(200) DEFAULT NULL,
  coupon_selector    VARCHAR(200) DEFAULT NULL,
  default_days       SMALLINT UNSIGNED NOT NULL DEFAULT 7,   -- expiry when the shop shows none
  min_percent        SMALLINT UNSIGNED NOT NULL DEFAULT 1,
  auto_publish       TINYINT(1) NOT NULL DEFAULT 0,          -- 0 = admin reviews fetched deals first
  is_enabled         TINYINT(1) NOT NULL DEFAULT 1,
  interval_hours     SMALLINT UNSIGNED NOT NULL DEFAULT 12,
  last_run_at        DATETIME DEFAULT NULL,
  last_status        VARCHAR(20)  DEFAULT NULL,
  last_message       VARCHAR(500) DEFAULT NULL,
  last_found         INT UNSIGNED NOT NULL DEFAULT 0,
  created_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at         TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_scraper_shop (shop_id),
  CONSTRAINT fk_scraper_shop FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT chk_scraper_percent CHECK (min_percent <= 100)
) ENGINE=InnoDB;
