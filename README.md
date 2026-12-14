# DiscoDeal - Discount Website

Find discounts from shops in one place. Visitors browse, search and filter deals; users register, save favorites and submit deals; admins manage everything from a dashboard.

**Auto-fetch:** DiscoDeal can also read deals straight from a shop's own website on a schedule. It respects robots.txt, adds new deals, updates price changes, expires deals that end, and never creates duplicates. Set up per shop from the admin panel; see section 6b.

**Tested:** 85 automated tests (pytest).

**Stack:** HTML + CSS + vanilla JavaScript (Fetch API) · Python + FastAPI + Pydantic + SQLAlchemy · MySQL · Uvicorn · httpx + BeautifulSoup (auto-fetch). No Node.js, no frameworks.

---

## 1. What you need (install once, on Windows)

1. **Python 3.11 or newer** - download from python.org. In the installer **tick "Add Python to PATH"**. Check: open Command Prompt and run `python --version`.
2. **MySQL Server 8.0.16 or newer** - download "MySQL Installer" from mysql.com and choose *Server only* (or *Developer Default* to also get Workbench). Remember the **root password** you set. Make sure the MySQL service is running (Windows: *Services* -> *MySQL80* -> Running).

## 2. Easiest setup (two double-clicks)

1. Double-click **`setup.bat`**. It will: create a virtual environment, install the packages, ask for your MySQL password and create your `.env` file (with a random secret key), then build the database and sample data.
2. Double-click **`start.bat`**, then open **http://localhost:8000**.

That's it. Skip to section 5 for the sample logins.

## 3. Manual setup (if you prefer, or if setup.bat reports a problem)

Open Command Prompt in the `discount-website` folder:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Open `.env` in Notepad and set:
- `DB_PASSWORD` - your MySQL root password (if it contains `#` or `"`, wrap it in double quotes).
- `SECRET_KEY` - a long random string. Make one with: `python -c "import secrets; print(secrets.token_urlsafe(48))"`

Create the database - **either** run the helper:

```
python scripts\setup_database.py
```

**or** use MySQL Workbench: open `database/schema.sql` and run it (lightning-bolt button), then open `database/seed.sql` and run it.

Start the server:

```
uvicorn backend.main:app --reload
```

## 4. Check that it works

| Open | You should see |
|---|---|
| http://localhost:8000/api/health | `{"status":"ok","database":"connected"}` |
| http://localhost:8000 | The home page with deals, categories and shops |
| http://localhost:8000/docs | Interactive API documentation |
| http://localhost:8000/admin/dashboard.html | The admin dashboard (after logging in as admin) |

## 5. Sample accounts (from `database/seed.sql`)

| Role | Email | Password |
|---|---|---|
| Admin | `admin@discodeal.com` | `Admin@12345` |
| User | `user@discodeal.com` | `User@12345` |

**Change both passwords after your first login** (Settings in the admin area, or My Account for users). Logging in as admin goes straight to the dashboard.

---

## 6. What's in the website

**Public pages** - Home (hero, category tiles, percentage buttons, Trending Deals, Popular Shops), Categories, Deals (search, filters, sorting, "Load more"), Shops (search and filter), Shop details (active and expired offers), Deal details (coupon code with Copy button, terms, Visit Shop).

**User pages** - Register, Login (remember me, safe redirect back to where you were), Submit Deal (goes to the admin as *Pending*), My Account (edit profile, change password, submission status with admin notes, favorites).

**Admin** (`/admin/`, admins only) - Dashboard (live numbers and charts), Manage Discounts (add, edit, delete, publish/unpublish, search and filter), Manage Shops (logo upload, deactivate, delete), Manage Categories, Manage Users (search, view, activate/deactivate), Submitted Deals (review, approve, reject, publish), Expired Discounts (renew or delete), Reports, Settings (account, password, activity log).

## 6b. Auto-fetch: deals straight from shop websites

DiscoDeal can read deals from a shop's own sale page by itself (this is called *web scraping*), so you don't have to type them.

**Try it in one minute (demo shop included):**
1. Log in as admin and open **Manage Shops**. Search for **Demo Fashion House**.
2. Click **Auto-fetch**, then **Test (no saving)**. You'll see the 6 products it read and which 5 count as deals.
3. Click **Save & fetch now**. Open the shop on the website and the deals are there.
4. Change a price or delete a product box in `frontend/demo-shop/offers.html`, press **Save & fetch now** again, and watch DiscoDeal update the price or expire the removed deal.

**Adding a real shop:**
1. Open the shop's sale page in Chrome. Right-click a product and choose **Inspect**.
2. Find the class names of the product box, title, price, old price, badge and link (add a dot in front: `class="product-card"` becomes `.product-card`).
3. In **Manage Shops > Auto-fetch**, paste the URL and the selectors, press **Test**, fix anything that is missing, then **Save**.
4. Leave *Publish fetched deals immediately* **off** at first: new deals arrive unpublished, so you can check them in **Manage Discounts** before visitors see them.

**What it does automatically:**
- Fetches every enabled shop on its own interval (default every 12 hours) while the server is running.
- Reads prices like `৳ 1,250`, `Tk. 1250` and Bengali digits (`৳ ১,২৫০`). If there is no discount badge, it works out the % from the two prices.
- Does **not** create duplicates: a product it has seen before (same link) is updated.
- Expires deals that disappeared from the shop's page. If a page suddenly shows **no** products (the shop changed its design), it does *not* expire anything. It reports an error instead.
- Respects the shop's `robots.txt`: if the shop says bots may not read the page, it stops and tells you.

**Limits (say these honestly in your report or demo):**
- **Pages built with JavaScript** (many big marketplaces, e.g. those that show products only after the page loads) send almost empty HTML, so nothing is found. The Test button tells you when this happens. Those shops need an official API or feed instead.
- When a shop **redesigns** its site, its selectors must be updated.
- **Check each shop's Terms of Service** before fetching it, keep the interval polite (6 to 24 hours), and say which shop the deal came from (DiscoDeal links every deal to the shop's page).

**Settings in `.env`:** `SCRAPER_SCHEDULER` (automatic fetching on/off), `SCRAPER_CHECK_MINUTES`, and `SCRAPER_ALLOW_LOCAL`. That last one must be `true` for the demo shop on your own PC and **`false` before putting the site online**, so nobody can use the fetcher to reach your private network.

**Already set up the database before this feature?** Either rebuild it with `python scripts\setup_database.py` (erases data), or keep your data and run `database/migrations/001_auto_fetch.sql` once in MySQL Workbench. In both cases, add the three `SCRAPER_...` lines from `.env.example` to your `.env`, and run `pip install -r requirements.txt` again.

## 7. Folder structure

```
discount-website/
├── frontend/              the website (served by FastAPI at http://localhost:8000)
│   ├── index.html         home page
│   ├── pages/             login, register, deals, shops, categories, submit-deal, profile ...
│   ├── admin/             the nine admin pages
│   ├── css/               base.css (colors, header, footer) · pages.css · user.css · admin.css
│   ├── js/                layout.js (shared header+footer) · api.js (talks to the API) · ui.js · one script per page
│   ├── demo-shop/         a pretend shop page used to demo auto-fetch
│   └── assets/            put the hero photos here (see assets/README.txt)
├── backend/
│   ├── main.py            starts the app
│   ├── config.py          reads .env
│   ├── database.py        MySQL connection
│   ├── models/            database tables as Python classes
│   ├── schemas/           Pydantic: checks all incoming data
│   ├── routers/           the API endpoints (auth, shops, discounts, scrapers, admin ...)
│   ├── services/          search/filter logic, dashboard statistics, scraper (auto-fetch)
│   ├── dependencies/      "is the user logged in / an admin?"
│   ├── utils/             password hashing, tokens, upload checks
│   └── tests/             automated tests
├── database/              schema.sql (tables), seed.sql (sample data), migrations/ (upgrades)
├── scripts/               setup_database.py, make_env.py, generate_api_docs.py
├── docs/                  API.md, TESTING.md
├── uploads/               uploaded logos (created by the app)
├── .env.example · requirements.txt · setup.bat · start.bat
```

## 8. Important design decisions (in simple words)

- **One header and footer for the whole site.** They live only in `frontend/js/layout.js`. Every page just has two empty `<div>`s. If you (or a teammate) want to change the menu, change it there once. Pages must **not** contain their own header/footer.
- **The backend serves the frontend.** One command runs everything, and there are no browser cross-origin problems on your own PC.
- **Passwords are never stored as text.** They are hashed with bcrypt. Login uses a signed token (JWT) that expires after 12 hours (`ACCESS_TOKEN_EXPIRE_MINUTES`).
- **Roles are checked on the server.** Hiding a button is not security, so every admin API refuses non-admins (403). Nobody can register as an admin.
- **Search uses safe SQL with LIKE** on title, description, shop name and category name. Typing `%` or `_` searches for those characters. All queries are parameterised, so SQL injection does not work.
- **Dates decide active/expired.** A deal is *active* when today is between its start and expiry dates. Nothing needs to run in the background.
- **Uploads are checked by their contents,** not their file name. Only real JPG/PNG/WEBP images up to 2 MB are accepted (SVG is blocked because it can carry scripts).
- **Server errors are logged, not shown.** Users see a friendly message; the details appear in the Command Prompt window.

## 9. Not included (honest list)

- **"Continue with Google"** appears in your Figma but needs a Google developer account and keys. The button is shown disabled ("coming soon").
- **"Forgot password" by email** needs an email service. The link currently tells the user to contact support. Admins can't reset a user's password yet either.
- **Login attempt limiting** (blocking repeated wrong passwords) is not built. Add it before putting the site on the public internet.
- **Hero photos** from Figma are not in the files I can see: add `hero-1.jpg`, `hero-2.jpg`, `hero-3.jpg` to `frontend/assets/` (see the note there).
- Font Awesome icons load from the internet (cdnjs). Offline, icons won't show.

## 10. Running the automated tests

```
venv\Scripts\activate
python -m pytest backend/tests -v
```

The tests use a temporary database file, so your real data is never touched. See `docs/TESTING.md` for the full checklist and `docs/API.md` for every endpoint.

## 11. Troubleshooting

| Problem | Fix |
|---|---|
| `python` is not recognized | Reinstall Python and tick "Add Python to PATH", then open a new Command Prompt |
| `/api/health` shows `"database":"unavailable"` | MySQL is not running, or `DB_PASSWORD` in `.env` is wrong |
| `Field required ... SECRET_KEY` on start | You have no `.env` file, or `SECRET_KEY` is empty. Run `python scripts\make_env.py` |
| `Access denied for user 'root'` | Wrong MySQL password in `.env` |
| `Unknown database 'discodeal'` | Run `python scripts\setup_database.py` |
| Port 8000 already in use | Run `uvicorn backend.main:app --reload --port 8001` and open `localhost:8001` (add it to `CORS_ORIGINS` only if you serve the frontend elsewhere) |
| Pages are blank or icons missing | Hard-refresh with Ctrl+F5; check you opened `localhost:8000` and not the HTML file directly |
| Setting up again from scratch | `python scripts\setup_database.py` erases and rebuilds the database after you type YES |

## 12. Before putting this online

Change the sample passwords, use a strong `SECRET_KEY`, set `SCRAPER_ALLOW_LOCAL=false`, set `CORS_ORIGINS` to your real domain, serve over HTTPS, add login attempt limiting, and use a dedicated MySQL user instead of `root`.
