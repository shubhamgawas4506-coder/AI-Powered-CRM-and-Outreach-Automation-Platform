# End-to-End Testing Report (Sarthak Mandhare)

I ran end-to-end testing on the app locally using Google Chrome with the frontend on `http://localhost:5173` and the backend on `http://127.0.0.1:8000`. I checked all four role panels (Researcher, Campaign Manager, Developer, and Admin) without changing any source code.

Below are the errors I found, grouped into UI errors (with screenshots) and terminal/network errors.

---

## UI Errors (With Screenshots)

| # | Panel | Page | What went wrong | Screenshot |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Researcher, Admin | My Leads (`/my-leads`) | Enriching a sample lead fails with 422 (`Request validation failed. Please check the supplied data.`) | `02-researcher-my-leads-422.png` |
| 2 | Researcher, Admin | Enrichment Queue (`/enrichment`) | Enriching `lead-003` fails with 422 (`1 not completed. 0 credits used.`) | `03-researcher-enrichment-422.png` |
| 3 | All 4 Panels | HR Contacts (`/hr-contacts`) | Page fails to load with 500 (`The request could not be completed.`) | `04-researcher-hr-contacts-500.png` |
| 4 | All 4 Panels | HR Contacts (`/hr-contacts`) | Selecting `Valid` under Verification status fails with 422 | `05-researcher-hr-contacts-422.png` |
| 5 | All 4 Panels | Sign Out (`/campaigns/outcomes`, `/nonexistent`) | Clicking Sign Out shows `Not Signed In` without redirecting to `/login`, leaving the sidebar visible | `11-signout-auth-leak.png` |
| 6 | Campaign Manager, Admin | Campaign Manager (`/campaigns`) | Opens directly on the Draft Editor showing `Draft context is missing...` | `12-campmgr-campaigns-missing-context.png` |
| 7 | Developer, Admin | Error Center (`/error-center`) | `Save note` and `Mark resolved` fail with 404 (`PATCH /error_center/{id}` missing) | `17-dev-error-center-patch-404.png` |

---

### 1. My Leads enrichment returns 422 (`/my-leads`)
**Tested on:** Researcher, Admin

When I opened `/my-leads`, clicked **Load Sample Assigned Leads**, and then tried to enrich a lead (**Find HR Contact** -> **Snov.io** -> **Enrich Contact** -> **Confirm & Deduct Credits**), the call to `POST http://localhost:8000/api/v1/leads/lead-001/enrich` returned `422 (Unprocessable Content)`.

Also, if you click **Load Sample Assigned Leads** while the initial `/leads` request is still pending, the delayed failure wipes out the loaded sample cards and resets the page back to `"No assigned leads found"`.

![My Leads HTTP 422 error](Screenshots/e2e-sarthak/02-researcher-my-leads-422.png)

---

### 2. Enrichment Queue returns 422 (`/enrichment`)
**Tested on:** Researcher, Admin

On `/enrichment`, selecting `Bharat Fintech Solutions` (`lead-003`), picking **Snov.io**, and clicking **Enrich Contact (1)** -> **Confirm & Deduct Credits** hits `POST http://localhost:8000/api/v1/leads/lead-003/enrich`, which fails with `422 (Unprocessable Content)` and shows `"1 not completed. 0 credits used."` along with `"Request validation failed. Please check the supplied data."`.

![Enrichment Queue HTTP 422 error](Screenshots/e2e-sarthak/03-researcher-enrichment-422.png)

---

### 3. HR Contacts fails with 500 on load (`/hr-contacts`)
**Tested on:** Researcher, Campaign Manager, Developer, Admin

Opening `/hr-contacts` triggers `GET http://localhost:8000/api/v1/contacts?page=1&page_size=10`, which returns `500 (Internal Server Error)` and displays `"The request could not be completed."` with no offline fallback.

![HR Contacts HTTP 500 error](Screenshots/e2e-sarthak/04-researcher-hr-contacts-500.png)

---

### 4. HR Contacts `Valid` filter returns 422 (`/hr-contacts`)
**Tested on:** Researcher, Campaign Manager, Developer, Admin

Changing the **Verification status** dropdown to **Valid** sends `GET http://localhost:8000/api/v1/contacts?page=1&page_size=10&verification_status=valid`, which returns `422 (Unprocessable Content)` and shows `"Request validation failed. Please check the supplied data."`.

![HR Contacts HTTP 422 error](Screenshots/e2e-sarthak/05-researcher-hr-contacts-422.png)

---

### 5. Sign Out does not redirect to `/login` (`/campaigns/outcomes`, `/nonexistent`)
**Tested on:** All 4 Panels

When I clicked **Sign Out** in the top-right header from `/campaigns/outcomes` (or `/nonexistent`), the header changed to `Not Signed In`, but the app stayed on the same page and kept all sidebar navigation links (`Campaign Manager`, `Suppression List`, `System Health`, `Error Center`, `Admin Settings`) visible.

![Sign Out auth leak](Screenshots/e2e-sarthak/11-signout-auth-leak.png)

---

### 6. Campaign Manager opens with missing draft context (`/campaigns`)
**Tested on:** Campaign Manager, Admin

Clicking **Campaign Manager** in the sidebar opens `DraftEditorPage` directly instead of a campaign list, so it immediately shows `"Draft context is missing. Open this screen with draftId, or provide campaignId, opportunityId and recipientContactMethodId from the campaign workflow."`. The `← Campaign Manager` link also points back to `/campaigns` itself.

![Campaign Manager missing context error](Screenshots/e2e-sarthak/12-campmgr-campaigns-missing-context.png)

---

### 7. Error Center `Save note` and `Mark resolved` return 404 (`/error-center`)
**Tested on:** Developer, Admin

On `/error-center`, opening `job_sample_01`, typing a resolution note, and clicking **Save note** (or **Mark resolved**) sends `PATCH http://localhost:8000/api/v1/error_center/err_001`, which returns `404 (Not Found)` with `"The server could not save this change (PATCH /error_center/{id} may not be available yet). Your changes were not saved."`.

![Error Center PATCH 404 error](Screenshots/e2e-sarthak/17-dev-error-center-patch-404.png)

---

## Terminal & Network Log Errors

### 1. Backend startup crash (`ModuleNotFoundError: No module named 'bs4'`)
Following `README.md` (`pip install -r backend/requirements.txt`) and running `uvicorn backend.app.main:app --reload --port 8000` crashes on startup because `automation/scrapers/sources/mlh.py` imports `bs4`, which is missing from `backend/requirements.txt`.

```text
INFO:     Waiting for application startup.
ERROR:    Traceback (most recent call last):
  File "C:\Project FP\AI-Powered-CRM-and-Outreach-Automation-Platform\backend\app\main.py", line 70, in lifespan
    register_builtin_scrapers()
  File "C:\Project FP\AI-Powered-CRM-and-Outreach-Automation-Platform\automation\scrapers\registry.py", line 346, in register_builtin_scrapers
    from automation.scrapers.sources.mlh import MLHScraper
  File "C:\Project FP\AI-Powered-CRM-and-Outreach-Automation-Platform\automation\scrapers\sources\mlh.py", line 12, in <module>
    from bs4 import BeautifulSoup, Tag
ModuleNotFoundError: No module named 'bs4'

ERROR:    Application startup failed. Exiting.
```

---

### 2. Database timeouts cause 500s and CORS failures on `/leads`, `/users`, `/campaigns`, `/suppression`
When PostgreSQL isn't reachable (no `.env` configured locally), DB-backed endpoints hang for ~12–20 seconds before timing out on the backend and failing with CORS errors in Chrome. In the Researcher `/pipeline` panel, switching to **Kanban** also stays stuck on `"Loading Kanban board..."` while `/leads` hangs.

PowerShell API check output:
```text
/health -> 200
/system/health -> 200
/leads -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
/users -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
/contacts -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
/campaigns -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
/suppression -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
```

Uvicorn terminal log:
```text
WARNING: Neon wake-up delay on first connection attempt (couldn't get a connection after 10.00 sec). Retrying in 2s...
ERROR: Failed to initialize database connection pool: couldn't get a connection after 10.00 sec
psycopg_pool.PoolTimeout: couldn't get a connection after 10.00 sec
INFO: 127.0.0.1:54784 - "GET /api/v1/leads HTTP/1.1" 500 Internal Server Error
```

Chrome DevTools console:
```text
Access to fetch at 'http://localhost:8000/api/v1/leads?...' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource.
GET http://localhost:8000/api/v1/leads?... net::ERR_FAILED
```

---

### 3. Admin Settings endpoints return 404 & no sidebar link (`/admin/settings`)
There is no link or tab on `/admin` (`Users & Roles`) or in the sidebar to open `/admin/settings`. When opened directly, these requests all fail with 404:

```text
GET http://localhost:8000/api/v1/admin/settings/keys -> 404 (Not Found)
GET http://localhost:8000/api/v1/admin/sources -> 404 (Not Found)
GET http://localhost:8000/api/v1/admin/sources/company-careers/runs?limit=20 -> 404 (Not Found)
```

---

### 4. Campaign Approval revoke blocker & RBAC direct-URL access leaks
- **Approval Revoke (`/campaigns/approval` — Campaign Manager, Admin):** `POST /api/v1/approvals` fails with `net::ERR_FAILED` (CORS) and falls back to offline mode. Clicking **Revoke Approval** shows `"Backend Revocation Endpoint Not Implemented (FE-23 Blocker) — contracts/openapi.yaml does not expose DELETE /approvals/:id."`.
- **RBAC route leaks (direct URL access without 403 or redirect):**
  - **Researcher** can open `/campaigns`, `/campaigns/approval`, `/campaigns/outcomes`, `/suppression`, and `/system-health`.
  - **Campaign Manager** can open `/my-leads` and `/system-health`.
  - **Developer** can open `/my-leads`, `/campaigns`, and `/suppression`.
