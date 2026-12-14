-- =====================================================================
-- DiscoDeal - MySQL schema  (requires MySQL 8.0.16 or newer)
-- Run this file FIRST, then seed.sql
-- =====================================================================
CREATE DATABASE IF NOT EXISTS discodeal
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE discodeal;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS shop_scrapers;
DROP TABLE IF EXISTS admin_activity_logs;
DROP TABLE IF EXISTS favorites;
DROP TABLE IF EXISTS deal_submissions;
DROP TABLE IF EXISTS discounts;
DROP TABLE IF EXISTS shops;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. users ------------------------------------------------------------
CREATE TABLE users (
  id            INT UNSIGNED NOT NULL AUTO_INCREMENT,
  full_name     VARCHAR(100) NOT NULL,
  email         VARCHAR(255) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,              -- bcrypt hash, never plain text
  role          ENUM('user','admin') NOT NULL DEFAULT 'user',
  is_active     TINYINT(1) NOT NULL DEFAULT 1,
  created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_email (email),
  KEY idx_users_role (role)
) ENGINE=InnoDB;

-- 2. categories ---------------------------------------------------------
CREATE TABLE categories (
  id         INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name       VARCHAR(80)  NOT NULL,
  slug       VARCHAR(100) NOT NULL,
  icon       VARCHAR(100) DEFAULT NULL,             -- Font Awesome class, e.g. "fa-solid fa-shirt"
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_categories_name (name),
  UNIQUE KEY uq_categories_slug (slug)
) ENGINE=InnoDB;

-- 3. shops --------------------------------------------------------------
CREATE TABLE shops (
  id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
  name        VARCHAR(120) NOT NULL,
  slug        VARCHAR(140) NOT NULL,
  category_id INT UNSIGNED DEFAULT NULL,
  description VARCHAR(500) DEFAULT NULL,
  logo_url    VARCHAR(255) DEFAULT NULL,            -- e.g. /uploads/logos/aarong.png
  website_url VARCHAR(255) DEFAULT NULL,
  is_active   TINYINT(1) NOT NULL DEFAULT 1,
  created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_shops_name (name),
  UNIQUE KEY uq_shops_slug (slug),
  KEY idx_shops_category (category_id),
  KEY idx_shops_active (is_active),
  CONSTRAINT fk_shops_category FOREIGN KEY (category_id)
    REFERENCES categories (id) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 4. discounts ----------------------------------------------------------
CREATE TABLE discounts (
  id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
  shop_id          INT UNSIGNED NOT NULL,
  category_id      INT UNSIGNED NOT NULL,
  title            VARCHAR(200) NOT NULL,
  description      TEXT,
  discount_percent TINYINT UNSIGNED NOT NULL DEFAULT 0,
  original_price   DECIMAL(10,2) DEFAULT NULL,
  discounted_price DECIMAL(10,2) DEFAULT NULL,
  coupon_code      VARCHAR(50)  DEFAULT NULL,
  deal_type        ENUM('coupon','sale','cashback','free_delivery') NOT NULL DEFAULT 'sale',
  availability     ENUM('online','in_store','both') NOT NULL DEFAULT 'online',
  start_date       DATE NOT NULL,
  expiry_date      DATE NOT NULL,
  terms            TEXT,
  source_url       VARCHAR(255) DEFAULT NULL,
  external_key     VARCHAR(64)  DEFAULT NULL,       -- set on auto-fetched deals so a re-fetch updates instead of duplicating
  is_published     TINYINT(1) NOT NULL DEFAULT 1,
  views_count      INT UNSIGNED NOT NULL DEFAULT 0,  -- used for "most popular shops" report
  created_by       INT UNSIGNED DEFAULT NULL,
  created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_discounts_shop_external (shop_id, external_key),
  KEY idx_discounts_shop (shop_id),
  KEY idx_discounts_category (category_id),
  KEY idx_discounts_percent (discount_percent),
  KEY idx_discounts_expiry (expiry_date),
  KEY idx_discounts_listing (is_published, expiry_date),
  KEY idx_discounts_created (created_at),
  FULLTEXT KEY ft_discounts_search (title, description),
  CONSTRAINT fk_discounts_shop     FOREIGN KEY (shop_id)     REFERENCES shops (id)      ON DELETE CASCADE  ON UPDATE CASCADE,
  CONSTRAINT fk_discounts_category FOREIGN KEY (category_id) REFERENCES categories (id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_discounts_user     FOREIGN KEY (created_by)  REFERENCES users (id)      ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT chk_discount_percent  CHECK (discount_percent <= 100),
  CONSTRAINT chk_discount_dates    CHECK (expiry_date >= start_date)
) ENGINE=InnoDB;

-- 5. deal_submissions ---------------------------------------------------
CREATE TABLE deal_submissions (
  id               INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id          INT UNSIGNED NOT NULL,
  shop_name        VARCHAR(120) NOT NULL,
  title            VARCHAR(200) NOT NULL,
  category_id      INT UNSIGNED DEFAULT NULL,
  discount_percent TINYINT UNSIGNED NOT NULL DEFAULT 0,
  original_price   DECIMAL(10,2) DEFAULT NULL,
  discounted_price DECIMAL(10,2) DEFAULT NULL,
  coupon_code      VARCHAR(50)  DEFAULT NULL,
  description      TEXT,
  start_date       DATE NOT NULL,
  expiry_date      DATE NOT NULL,
  source_url       VARCHAR(255) DEFAULT NULL,
  status           ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
  admin_note       VARCHAR(500) DEFAULT NULL,
  reviewed_by      INT UNSIGNED DEFAULT NULL,
  reviewed_at      DATETIME DEFAULT NULL,
  discount_id      INT UNSIGNED DEFAULT NULL,        -- set when an approved submission is published
  created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_sub_user (user_id),
  KEY idx_sub_status (status),
  KEY idx_sub_category (category_id),
  CONSTRAINT fk_sub_user     FOREIGN KEY (user_id)     REFERENCES users (id)      ON DELETE CASCADE  ON UPDATE CASCADE,
  CONSTRAINT fk_sub_category FOREIGN KEY (category_id) REFERENCES categories (id) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_sub_reviewer FOREIGN KEY (reviewed_by) REFERENCES users (id)      ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT fk_sub_discount FOREIGN KEY (discount_id) REFERENCES discounts (id)  ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT chk_sub_percent CHECK (discount_percent <= 100),
  CONSTRAINT chk_sub_dates   CHECK (expiry_date >= start_date)
) ENGINE=InnoDB;

-- 6. favorites ----------------------------------------------------------
CREATE TABLE favorites (
  id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
  user_id     INT UNSIGNED NOT NULL,
  discount_id INT UNSIGNED NOT NULL,
  created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_favorites_user_discount (user_id, discount_id),   -- one heart per deal per user
  KEY idx_fav_discount (discount_id),
  CONSTRAINT fk_fav_user     FOREIGN KEY (user_id)     REFERENCES users (id)     ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT fk_fav_discount FOREIGN KEY (discount_id) REFERENCES discounts (id) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 7. admin_activity_logs ------------------------------------------------
CREATE TABLE admin_activity_logs (
  id          INT UNSIGNED NOT NULL AUTO_INCREMENT,
  admin_id    INT UNSIGNED DEFAULT NULL,
  action      VARCHAR(60)  NOT NULL,                 -- e.g. 'create','update','delete','approve','reject'
  entity_type VARCHAR(40)  NOT NULL,                 -- e.g. 'discount','shop','category','user','submission'
  entity_id   INT UNSIGNED DEFAULT NULL,
  details     VARCHAR(500) DEFAULT NULL,
  ip_address  VARCHAR(45)  DEFAULT NULL,
  created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_log_admin (admin_id),
  KEY idx_log_entity (entity_type, entity_id),
  KEY idx_log_created (created_at),
  CONSTRAINT fk_log_admin FOREIGN KEY (admin_id) REFERENCES users (id) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 8. shop_scrapers (auto-fetch deals from a shop's website) -----------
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
