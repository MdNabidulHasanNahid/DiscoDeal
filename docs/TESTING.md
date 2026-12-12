# DiscoDeal - Testing checklist

## A. Automated tests (run these first)

```
venv\Scripts\activate
python -m pytest backend/tests -v
```

Expected: **65 passed**. They cover registration, login, password rules, roles, categories, shops, discounts, search, filters, sorting, pagination, uploads, favorites, submissions, approval, admin statistics, user management and the activity log. They use a temporary database file.

Results from the build session: 65 passed on SQLite **and** on MariaDB 10.11 (a MySQL-compatible server) with the real `schema.sql`/`seed.sql` loaded. A live run against the seeded database confirmed: 11 active deals, 2 expired, 50%+ filter = 1 deal, search "pizza" works, admin dashboard shows 13 / 11 / 2 / 11 shops / 7 categories / 1 user / 1 pending, and a normal user is refused (403) by the admin API.

Real-browser checks (headless Chrome) were also run for every public, user and admin page: 27 + 28 + 52 checks passed, with no JavaScript errors and no sideways scrolling at 375 px wide. These scripts are not part of the download.

## B. Manual checklist (tick as you go)

### Setup
- [ ] `setup.bat` finishes without errors (or the manual steps work)
- [ ] `http://localhost:8000/api/health` shows `connected`
- [ ] MySQL has 7 tables in database `discodeal`; `discounts` has 13 rows

### Public site
- [ ] Header and footer look identical on Home, Shops, Categories, Deals, Login, Register, Submit Deal, Profile
- [ ] Home: hero text, 7 category tiles, 4 percentage buttons, Trending Deals, Popular Shops
- [ ] Clicking each percentage button changes the deals shown (All / Up to 20% / 20-50% / 50%+)
- [ ] Clicking a category tile opens the Deals page for that category
- [ ] Categories page shows every category with its deal count
- [ ] Header search finds deals by title, shop name, category name and description words
- [ ] Deals page: percent, deal type, availability, status filters and sorting work together with search
- [ ] "Load more deals" adds more cards; an empty result shows a friendly message
- [ ] Shops page: search and category filter work; Visit Shop opens the shop website in a new tab
- [ ] Shop details: Active offers and Expired offers tabs
- [ ] Deal details: price, coupon with Copy button, terms, dates, Visit Shop button
- [ ] A wrong link (`deal.html?id=99999`) shows a friendly message, not a blank page

### Accounts
- [ ] Register: weak password, mismatched passwords and a duplicate email each show a clear message
- [ ] After registering you are logged in; the header shows your name and Logout
- [ ] Login with a wrong password shows "Invalid email or password"
- [ ] "Remember me" off: closing the browser logs you out; on: you stay logged in
- [ ] Logout works; opening My Account while logged out asks you to log in
- [ ] Heart icon while logged out sends you to Login; while logged in it saves/removes the favorite
- [ ] My Account: edit name/email, change password (login with the new one works), see favorites
- [ ] Submit Deal: validation messages (price, dates, link); success page; status shows **Pending** in My Account

### Admin (log in as admin@discodeal.com)
- [ ] Dashboard numbers match MySQL (compare with `SELECT COUNT(*) ...`); chart range selector works
- [ ] A normal user opening `/admin/dashboard.html` sees "Admin access only"
- [ ] Discounts: add, edit, search, filter, publish/unpublish (hidden deals disappear from the public site), delete
- [ ] Shops: add with a PNG logo, reject a non-image file, deactivate (disappears from the public site), delete (warns when the shop has deals)
- [ ] Categories: create, edit, delete (blocked while it has deals)
- [ ] Users: search, view, deactivate (that user is logged out immediately), activate; no button on your own row
- [ ] Submitted Deals: approve (deal appears on the public site, user sees Approved + note), reject (user sees Rejected + note)
- [ ] Expired Discounts: lists only expired deals; renewing the expiry date moves one out
- [ ] Reports: four sections show real numbers
- [ ] Settings: change your password; activity log lists your actions
- [ ] Logout ends the session

### Security spot checks
- [ ] `http://localhost:8000/api/admin/dashboard` in the browser (no login) shows "Please log in to continue"
- [ ] Search for `' OR 1=1 --` shows no results and no error
- [ ] Create a deal titled `<b>test</b>`: it shows as plain text everywhere
- [ ] `/api/auth/login` responses never contain the password or hash
- [ ] Your real `.env` is not shared with anyone and not inside any zip you send

### Responsive (browser dev tools, Ctrl+Shift+M)
- [ ] 1280 px desktop, 768 px tablet, 375 px phone: no sideways scrolling on any page
- [ ] Phone: the menu button opens the navigation; the Deals page has a Filters button; the admin sidebar opens from the menu button
