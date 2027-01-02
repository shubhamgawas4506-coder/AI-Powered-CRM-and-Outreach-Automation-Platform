# End-to-End Testing Report — Errors & Proof (All 4 Panels)

**Project:** AI-Powered Lead Intelligence, CRM & Outreach Automation Platform  
**Date:** 2 January 2027  
**Tester:** Sarthak Mandhare  
**Environment:** Google Chrome | Frontend `http://localhost:5173` | Backend `http://127.0.0.1:8000`  
**Panels Tested:** Researcher, Campaign Manager, Developer, Admin  
**Note:** No application source code was modified. This report is split into **Part 1 (UI Error Screenshots)** and **Part 2 (PowerShell / Terminal & Network Log Proof)**.

---

# Part 1: UI Errors (With Screenshot Proof)

| ID | Panel (Role) | Page / Route | Visible Error | Screenshot |
| :--- | :--- | :--- | :--- | :--- |
| **UI-01** | Researcher, Admin | My Leads (`/my-leads`) | `Request validation failed. Please check the supplied data.` (`POST /leads/lead-001/enrich` -> `422`) | `02-researcher-my-leads-422.png` |
| **UI-02** | Researcher, Admin | Enrichment Queue (`/enrichment`) | `1 not completed. 0 credits used.` + `Request validation failed. Please check the supplied data.` (`POST /leads/lead-003/enrich` -> `422`) | `03-researcher-enrichment-422.png` |
| **UI-03** | All 4 Panels | HR Contacts (`/hr-contacts`) | `The request could not be completed.` (`GET /contacts` -> `500`) | `04-researcher-hr-contacts-500.png` |
| **UI-04** | All 4 Panels | HR Contacts (`/hr-contacts`) | `Request validation failed. Please check the supplied data.` (`GET /contacts?...&verification_status=valid` -> `422`) | `05-researcher-hr-contacts-422.png` |
| **UI-05** | All 4 Panels | Sign Out (`/campaigns/outcomes`, `/nonexistent`) | Header shows `Not Signed In` without redirecting to `/login`, leaving full Admin sidebar exposed | `11-signout-auth-leak.png` |
| **UI-06** | Campaign Manager, Admin | Campaign Manager (`/campaigns`) | `Draft context is missing. Open this screen with draftId, or provide campaignId, opportunityId and recipientContactMethodId from the campaign workflow.` | `12-campmgr-campaigns-missing-context.png` |
| **UI-07** | Developer, Admin | Error Center (`/error-center`) | `The server could not save this change (PATCH /error_center/{id} may not be available yet). Your changes were not saved.` (`PATCH /error_center/err_001` -> `404`) | `17-dev-error-center-patch-404.png` |

---

### UI-01: My Leads Inline Enrichment Fails With HTTP 422 (`/my-leads`)
- **Panel:** Researcher (also reproduces on Admin)
- **Page:** My Assigned Leads (`/my-leads`)
- **Steps to Reproduce:**
  1. Open `/my-leads` and click **Load Sample Assigned Leads**. *(Note: if clicked while initial `/leads` call is still in-flight, the delayed failure resets the list back to `"No assigned leads found"`.)*
  2. Click **Find HR Contact** -> select **Snov.io** -> **Enrich Contact** -> **Confirm & Deduct Credits**.
- **Error:** `POST http://localhost:8000/api/v1/leads/lead-001/enrich` returns `422 (Unprocessable Content)`.
- **Screenshot:**  
  ![My Leads HTTP 422 error](Screenshots/e2e-sarthak/02-researcher-my-leads-422.png)

---

### UI-02: Enrichment Queue Fails With HTTP 422 (`/enrichment`)
- **Panel:** Researcher (also reproduces on Admin)
- **Page:** Contact Enrichment Queue (`/enrichment`)
- **Steps to Reproduce:**
  1. Open `/enrichment`, select `Bharat Fintech Solutions` (`lead-003`), pick **Snov.io**.
  2. Click **Enrich Contact (1)** -> **Confirm & Deduct Credits**.
- **Error:** `POST http://localhost:8000/api/v1/leads/lead-003/enrich` returns `422 (Unprocessable Content)`.
- **Screenshot:**  
  ![Enrichment Queue HTTP 422 error](Screenshots/e2e-sarthak/03-researcher-enrichment-422.png)

---

### UI-03: HR Contacts Returns HTTP 500 on Load (`/hr-contacts`)
- **Panel:** All 4 Panels (Researcher, Campaign Manager, Developer, Admin)
- **Page:** HR Contacts Directory (`/hr-contacts`)
- **Steps to Reproduce:** Open `/hr-contacts`.
- **Error:** `GET http://localhost:8000/api/v1/contacts?page=1&page_size=10` returns `500 (Internal Server Error)` with no offline fallback.
- **Screenshot:**  
  ![HR Contacts HTTP 500 error](Screenshots/e2e-sarthak/04-researcher-hr-contacts-500.png)

---

### UI-04: HR Contacts `Valid` Filter Returns HTTP 422 (`/hr-contacts`)
- **Panel:** All 4 Panels (Researcher, Campaign Manager, Developer, Admin)
- **Page:** HR Contacts Directory (`/hr-contacts`)
- **Steps to Reproduce:** Open `/hr-contacts` and change **Verification status** to **Valid**.
- **Error:** `GET http://localhost:8000/api/v1/contacts?page=1&page_size=10&verification_status=valid` returns `422 (Unprocessable Content)`.
- **Screenshot:**  
  ![HR Contacts HTTP 422 error](Screenshots/e2e-sarthak/05-researcher-hr-contacts-422.png)

---

### UI-05: Sign Out Fails to Redirect & Exposes Full Sidebar While Unauthenticated
- **Panel:** All 4 Panels
- **Page:** Campaign Outcomes (`/campaigns/outcomes`) / 404 (`/nonexistent`)
- **Steps to Reproduce:** Open `/campaigns/outcomes` (or `/nonexistent`) and click **Sign Out** in the top-right header.
- **Error:** Header switches to `Not Signed In`, but user stays on the page with all restricted sidebar links (`Campaign Manager`, `Suppression List`, `System Health`, `Error Center`, `Admin Settings`) visible.
- **Screenshot:**  
  ![Sign Out auth leak](Screenshots/e2e-sarthak/11-signout-auth-leak.png)

---

### UI-06: Campaign Manager Opens With `"Draft context is missing."` (`/campaigns`)
- **Panel:** Campaign Manager (also reproduces on Admin)
- **Page:** Campaign Manager / AI Draft Review & Editor (`/campaigns`)
- **Steps to Reproduce:** Click **Campaign Manager** in the sidebar.
- **Error:** Opens `DraftEditorPage` showing `"Draft context is missing..."` with a circular `← Campaign Manager` link back to `/campaigns`.
- **Screenshot:**  
  ![Campaign Manager missing context error](Screenshots/e2e-sarthak/12-campmgr-campaigns-missing-context.png)

---

### UI-07: Error Center `"Save note"` & `"Mark resolved"` Return HTTP 404 (`/error-center`)
- **Panel:** Developer (also reproduces on Admin)
- **Page:** Automation Error Center (`/error-center`)
- **Steps to Reproduce:** Open `/error-center`, click **View details** on `job_sample_01`, type a note in **Resolution notes**, and click **Save note** (or **Mark resolved**).
- **Error:** `PATCH http://localhost:8000/api/v1/error_center/err_001` returns `404 (Not Found)`.
- **Screenshot:**  
  ![Error Center PATCH 404 error](Screenshots/e2e-sarthak/17-dev-error-center-patch-404.png)

---

<div style="page-break-after: always;"></div>

# Part 2: PowerShell / Terminal & Network Log Proof

### PS-01: Backend Startup Crash (`ModuleNotFoundError: No module named 'bs4'`)
- **Where:** PowerShell (`uvicorn backend.app.main:app --reload --port 8000`)
- **Steps to Reproduce:** Follow `README.md` (`pip install -r backend/requirements.txt`) and run `uvicorn backend.app.main:app --reload --port 8000`.
- **PowerShell Error Output:**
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

### PS-02: DB-Backed Endpoints Hang & Fail With `PoolTimeout` (HTTP 500) + CORS Error
- **Panels & Pages Affected:** All 4 Panels — `/pipeline`, `/hackathons`, `/system-health` (`Scraper Queue`), `/admin`, `/campaigns/approval`
- **PowerShell / Live API Probe Output:**
  ```text
  /health -> 200
  /system/health -> 200
  /leads -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
  /users -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
  /contacts -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
  /campaigns -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
  /suppression -> ERROR 500 The remote server returned an error: (500) Internal Server Error.
  ```
- **Uvicorn PowerShell Backend Traceback:**
  ```text
  {"timestamp": "...", "level": "WARNING", "logger": "backend.app.core.db", "message": "Neon wake-up delay on first connection attempt (couldn't get a connection after 10.00 sec). Retrying in 2s..."}
  {"timestamp": "...", "level": "ERROR", "logger": "backend.app.core.db", "message": "Failed to initialize database connection pool: couldn't get a connection after 10.00 sec"}
  psycopg_pool.PoolTimeout: couldn't get a connection after 10.00 sec
  INFO: 127.0.0.1:54784 - "GET /api/v1/leads HTTP/1.1" 500 Internal Server Error
  ```
- **Browser Console / Network Log:**
  ```text
  Access to fetch at 'http://localhost:8000/api/v1/leads?...' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource.
  GET http://localhost:8000/api/v1/leads?... net::ERR_FAILED
  ```
  *(In Researcher `/pipeline`, clicking the **Kanban** toggle also stayed stuck on `"Loading Kanban board..."` while `/leads` hung.)*

---

### PS-03: Admin Settings Missing Endpoints Return HTTP 404 (`/admin/settings`)
- **Panel:** Admin
- **Page:** Admin Settings (`/admin/settings`)
- **Network / Server Log:**
  ```text
  GET http://localhost:8000/api/v1/admin/settings/keys -> 404 (Not Found)
  GET http://localhost:8000/api/v1/admin/sources -> 404 (Not Found)
  GET http://localhost:8000/api/v1/admin/sources/company-careers/runs?limit=20 -> 404 (Not Found)
  ```
- **Additional Issue:** `/admin` (`Users & Roles`) has no sidebar link or tab to navigate to `/admin/settings` except direct URL access.

---

### PS-04: Campaign Approval Revoke Blocker & Role-Based Access (RBAC) Route Leaks
- **Campaign Approval (`Campaign Manager`, `Admin` — `/campaigns/approval`):**
  ```text
  POST http://localhost:8000/api/v1/approvals -> net::ERR_FAILED (CORS) -> falls back to "(Simulated Offline Mode)"
  Click "Revoke Approval" -> UI Error: "Backend Revocation Endpoint Not Implemented (FE-23 Blocker) — contracts/openapi.yaml does not expose DELETE /approvals/:id."
  ```
- **RBAC Direct-URL Leaks (Restricted Routes Accessible Without `403` or Redirect):**
  - **Researcher (`researcher@example.com`)** can directly open `/campaigns`, `/campaigns/approval`, `/campaigns/outcomes`, `/suppression`, and `/system-health`.
  - **Campaign Manager (`campaigns@example.com`)** can directly open `/my-leads` and `/system-health`.
  - **Developer (`developer@example.com`)** can directly open `/my-leads`, `/campaigns`, and `/suppression`.
