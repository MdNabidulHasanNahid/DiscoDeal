# DiscoDeal - Build Progress
Resume rule: tell Claude "continue with section N" and attach this file if the chat is new.

- [x] Section 0  Design analysis (unified header/footer/palette decided)
- [x] Section 0b Shared design system: frontend/css/base.css + frontend/js/layout.js
- [x] Section 1  Database: database/schema.sql + database/seed.sql (syntax-checked only; run on your MySQL to confirm)
- [x] Section 2  Backend core: config, DB connection, 7 models, register/login/me/profile/change-password, admin guard, 16 passing tests (run on SQLite; confirm on your MySQL)
- [x] Section 3  Backend APIs: categories, shops, discounts (search/filter/sort/pagination), uploads, favorites, submissions, admin dashboard/reports/users/logs. 64 passing tests (SQLite; confirm on your MySQL)
- [x] Section 4  Public pages: Home, Categories, Shops, Shop Details, Deal Details, Deals list (+ shared js/api.js, js/ui.js, css/pages.css). 27 headless-browser checks pass on SQLite; login.html is linked but built in Section 5
- [x] Section 5  User pages (Login, Register, Submit Deal, Profile)
- [x] Section 6  Admin dashboard
- [x] Section 7  Integration, testing, README
- [x] Section 8  Auto-fetch (scraper): per-shop CSS-selector settings in Manage Shops, Test/Fetch now, background schedule, robots.txt check, no duplicates, auto-expire, demo shop page. 84 tests pass; checked on MySQL-compatible DB in a browser

## Decisions
- FastAPI serves /frontend at "/", so links are root-based (/pages/shops.html).
- Header/footer exist ONLY in js/layout.js. Teammates must not copy-paste their own.
- Admin pages reuse base.css but have their own sidebar layout (admin/admin.css, Section 6).
