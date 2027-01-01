

# End-to-End QA Testing Report



**Project:** AI-Powered Lead Intelligence, CRM & Outreach Automation Platform  

**Version:** Lead Intelligence v1.0  

**Testing Type:** Manual Functional Testing and Frontend Automated Testing  

**Date:** 1 January 2027  

**Tester:** Jahnavi  

**Repository:** AI-Platform



---



## 1. Objective



The objective of this testing activity was to evaluate the application from an end user's perspective, verify the functionality of its pages and components, test role-based access, identify defects, and document the observed results.



No application source-code fixes were performed as part of this testing activity.



## 2. Test Environment



| Component | Details |

|---|---|

| Operating System | Windows |

| Browser | Google Chrome |

| Frontend | React, Vite |

| Frontend URL | http://localhost:5173 |

| Backend | FastAPI |

| Backend URL | http://localhost:8000 |

| Backend health endpoint | /api/v1/health |

| Python Environment | Virtual environment |

| Frontend Mode Configuration | VITE_USE_MOCKS=true |



## 3. Testing Scope



The following modules were included in testing:



- User authentication and role-based access

- Lead Pipeline and Discovery

- Hackathons

- My Leads

- Enrichment Queue

- Enrichment History

- HR Contacts

- Campaign Manager

- Suppression List

- System Health

- Error Center

- Admin Settings

- UI Kitchen Sink

- Frontend automated tests and production build



## 4. Test Execution Summary



### 4.1 Authentication and Role Testing



| Test Case | Expected Result | Actual Result | Status |

|---|---|---|---|

| Admin login | Admin dashboard opens | Login successful | PASS |

| Researcher login | Researcher dashboard opens | Login successful | PASS |

| Campaign Manager login | Campaign Manager dashboard opens | Login successful using correct demo credentials | PASS |

| Role-based navigation | Navigation reflects user permissions | Different navigation items displayed for different roles | PASS |

| Sign out | User session ends | Sign-out functionality available | PASS |



**Note:** The initial Campaign Manager login attempt failed because the backend was not running and an incorrect demo email was used. After starting the backend and using `campaigns@example.com`, login succeeded.



### 4.2 Functional Testing



| Module | Test Activities | Result |

|---|---|---|

| Lead Pipeline | Search, filters, score bands, contact status, assignments, table/Kanban views | PASS in initial mock-mode testing |

| Hackathons | Page loading, records, filters and registration links | PASS |

| My Leads | Assigned leads, sample data and page access | PASS |

| Enrichment Queue | Page access and displayed content | PASS |

| Enrichment History | Page access and displayed records | PASS |

| HR Contacts | Page access and displayed content | PASS |

| Suppression List | Page loading and displayed content | PASS |

| Error Center | Category filters, status filters, combined filters, View and Refresh | PASS |

| Admin Settings | User listing, Create User interface, form inputs and role options | PASS |

| UI Kitchen Sink | Buttons, modal, search, validation, dropdown and retry interaction | PARTIAL |

| Campaign Manager | Navigation and draft review access | FAIL |

| System Health | Dashboard refresh and source health refresh | FAIL |



### 4.3 Automated Frontend Testing



Previously executed frontend test results:



- Test files: 19 passed.

- Test cases: 199 passed.

- Production build completed successfully.

- Build processed 1,549 modules.

- React Router future-compatibility warnings were observed.



These automated results do not replace manual end-to-end verification.



## 5. Defects Identified



### BUG-001: Campaign Manager Navigation Opens Draft Review Without Required Context



**Severity:** High



**Module:** Campaign Manager



**Steps to Reproduce:**



1. Log in as Admin.

2. Select Campaign Manager from the sidebar.

3. Observe the page that opens.

4. Click the Campaign Manager back-navigation link.



**Expected Result:**



The Campaign Manager dashboard or campaign listing should open, and the back-navigation link should return the user to the Campaign Manager page.



**Actual Result:**



The application opens the AI Draft Review & Editor page and displays:



`Draft context is missing.`



The page indicates that a draft ID or the required campaign and recipient context is missing.



The back-navigation link does not return to the Campaign Manager page.



**Impact:**



Users cannot access the Campaign Manager through the expected navigation flow.



---



### BUG-002: System Health Dashboard Refresh Controls Do Not Work



**Severity:** High



**Module:** System Health



**Steps to Reproduce:**



1. Log in as Admin.

2. Open System Health.

3. Observe the dashboard metrics.

4. Click Refresh Now.

5. Open the Source Health Monitoring panel.

6. Click its Refresh control.



**Expected Result:**



Dashboard metrics and source health information should refresh and display updated information.



**Actual Result:**



- Dashboard Refresh Now does not update the displayed information.

- Source Health Refresh does not work.

- n8n Workflow Engine displays `Failed to fetch`.

- Database Connection displays `Failed to fetch`.

- Errors (Last 24 Hours) displays `Failed to fetch`.

- Scraper Queue displayed 6 pending items and Healthy status.



**Impact:**



Users cannot reliably refresh or monitor system health information.



---



### BUG-003: UI Kitchen Sink Interactive Components Do Not Function Correctly



**Severity:** Medium



**Module:** UI Kitchen Sink



**Steps to Reproduce:**



1. Log in to the application.

2. Open UI Kitchen Sink.

3. Test the displayed buttons and modal.

4. Test the search input and email validation.

5. Test the source dropdown.

6. Test the retry interaction.



**Expected Result:**



Buttons, modal, search, validation, dropdown and retry interactions should behave as demonstrated by the interface.



**Actual Result:**



- Several buttons did not respond as expected.

- Modal interaction did not work.

- Search interaction did not work.

- Email validation did not work.

- Source dropdown did not work.

- Retry displayed a browser alert containing `retrying`.



**Impact:**



The demonstration page does not provide the expected interactive behaviour for several components.



---



### OBS-001: Lead Pipeline Remains in Loading State During Backend-Enabled Testing



**Severity:** Medium - Pending Investigation



**Module:** Lead Pipeline



**Steps to Reproduce:**



1. Start the FastAPI backend.

2. Log in as Campaign Manager.

3. Open Lead Pipeline.

4. Observe the lead records area.



**Expected Result:**



Lead records should load and display successfully.



**Actual Result:**



The loading spinner remained visible, and the user reported that multiple sidebar pages were failing to fetch data.



The exact failing API request and root cause were not established during this test session.



**Impact:**



The user cannot reliably access page data during this testing session.



**Note:** This observation requires further investigation before being classified as a confirmed application defect.



## 6. Backend Verification



The backend was initially not running, resulting in a connection failure when attempting to access localhost:8000.



The backend was subsequently started successfully using:



`python -m uvicorn backend.app.main:app --reload --port 8000`



The following checks were completed:



| Check | Result |

|---|---|

| Backend startup | PASS |

| Health endpoint | PASS |

| Demo authentication endpoint | PASS |

| JWT access token generation | PASS |

| Frontend Campaign Manager login | PASS |



The correct health endpoint was:



`http://localhost:8000/api/v1/health`



The authentication endpoint was:



`http://localhost:8000/api/v1/auth/login`



The direct authentication request successfully returned an access token.



## 7. Testing Limitations



- Backend-enabled end-to-end data loading could not be fully verified.

- The exact cause of the repeated frontend fetch failures was not established.

- Developer-role testing was not completed.

- External integrations and real email dispatch were not tested.

- No source-code modifications or defect fixes were performed.

- Some functional checks were performed in mock mode, so their results should not be interpreted as proof of successful backend integration.



## 8. Overall Conclusion



The application provides several functional modules, and the initial frontend testing and automated test execution produced successful results.



However, manual testing identified issues in Campaign Manager navigation, System Health refresh functionality and UI Kitchen Sink interactions.



Additional investigation is required for the repeated API fetch failures observed during backend-enabled testing.



The findings have been documented with reproduction steps, expected behaviour, actual behaviour and impact.



**Testing Outcome:** Partially Passed - Defects Identified.




