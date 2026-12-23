# NexRole — Full-Stack Job & Internship Portal (Web App + REST API)

A full-stack, role-based hiring platform built with **Django 6.1**, **Bootstrap 5**, and **Django REST Framework (DRF)**. NexRole separates **Job Seeker** and **Recruiter** workflows, includes a recruiter mini-ATS with inline PDF resume preview and bulk status updates, features a hybrid tag/chip skill picker with live autocomplete and auto-creation, sends asynchronous HTML emails via Gmail SMTP, supports a 3-step email OTP password reset flow, and exposes JWT-secured REST APIs with interactive **Swagger / OpenAPI documentation**.

> **Live Demo:** `[Add Live URL after deployment]`  
> **Swagger API Docs:** `[Add Live URL]/api/docs/`

---

## Key Features

### Authentication & Security
- **Custom Role-Based User Model (`AbstractUser`):** Clean separation between `Job Seeker` (`role=0`) and `Recruiter` (`role=1`) accounts with role-scoped views and permissions.
- **Email OTP Forgot Password Flow:** Single-page 3-step reset flow (`Email → 6-Digit OTP → New Password`) using CSPRNG (`secrets`), timing-safe verification (`hmac.compare_digest`), 10-minute expiry, resend option, and 5-attempt lockout.
- **Account Security & Auth UX:** In-profile password change for both Seekers and Recruiters alongside OTP reset links and password visibility toggles on sign-in and registration forms.
- **Environment-Based Secrets:** Sensitive credentials (`SECRET_KEY`, Gmail SMTP App Password) managed via `.env` (`python-dotenv`).
- **Custom Error Pages:** Branded Bootstrap 5 `404` and standalone `500` error templates.

### Job Seeker Experience
- **Advanced Job Search & Filtering:** Search by title, skill, or company; filter by location, category, job type, work mode, and experience level; sort by newest, highest pay, or nearest deadline.
- **Profile Builder & Hybrid Skill Picker:** Manage bio, profile photo, social links (GitHub, LinkedIn, Portfolio), default PDF/DOC/DOCX resume, dynamic Experience and Education sections, plus a mobile-friendly tag/chip skill selector with autocomplete and automatic case-insensitive skill creation.
- **One-Click Apply & Duplicate Protection:** Apply using a saved profile resume or upload a custom file, backed by a database-level `UniqueConstraint` to prevent duplicate applications.
- **My Applications Tracker:** Paginated view with status filter pills (`Pending`, `Shortlisted`, `Interview`, `Hired`, `Rejected`), cover note toggle, and recruiter messages.
- **AJAX Saved Jobs & Responsive Navigation:** Instant bookmark/unbookmark toggle using JavaScript `Fetch API` with CSRF protection (`CandidateProfile.saved_jobs`) and full-card click navigation across home, dashboard, browse, and similar openings views.

### Recruiter Mini-ATS
- **Company Branding & Job CRUD:** Manage company profile/logo, post new openings with the hybrid required-skills picker, edit listings, toggle Active/Closed status, and view live applicant counts.
- **Applicant Screening Hub:** Filter applicants by job, skill, status, or experience level with database ownership scoping.
- **Bulk Status Updates & Notes:** Gmail-style multi-checkbox status updates with optional interview notes/Meet links.
- **Inline Resume Preview:** Embedded PDF resume viewer (`SAMEORIGIN` iframe) right inside the applicant review screen.
- **Asynchronous HTML Emails:** Non-blocking status/application notifications sent via `threading.Thread`, `EmailMultiAlternatives`, and Django 6.1 `MAILERS` (Gmail SMTP).

### REST API & Swagger Docs (`/api/`)
- **JWT Authentication:** Token-based authentication using `djangorestframework-simplejwt` (`Bearer` tokens).
- **Role & Ownership Guards:** Custom DRF permissions (`IsSeeker`, `IsRecruiter`) and queryset ownership scoping.
- **Interactive Documentation:** Auto-generated OpenAPI 3 schema and Swagger UI via `drf-spectacular` at `/api/docs/`.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.13, Django 6.1, Django ORM |
| **REST API** | Django REST Framework (DRF), SimpleJWT, drf-spectacular (Swagger / OpenAPI) |
| **Frontend** | HTML5, CSS3, Bootstrap 5, Bootstrap Icons, JavaScript (ES6+ / Fetch API) |
| **Email & Config** | Gmail SMTP (`MAILERS`), `threading`, `python-dotenv` |
| **Database** | PostgreSQL (with SQLite fallback for local development) |

---

## REST API Endpoints

Interactive documentation and live testing are available at **`/api/docs/`**.

| Group | Method | Endpoint | Access | Description |
| :--- | :---: | :--- | :--- | :--- |
| **Docs** | `GET` | `/api/docs/` | Public | Interactive Swagger UI |
| **Docs** | `GET` | `/api/schema/` | Public | Raw OpenAPI 3 JSON/YAML schema |
| **Auth** | `POST` | `/api/login/` | Public | Authenticate with email/username and receive JWT tokens |
| **Jobs** | `GET` | `/api/jobs/` | Public | List active jobs (paginated, supports `?q=` search) |
| **Jobs** | `GET` | `/api/jobs/<id>/` | Public | Retrieve details of a single active job |
| **Seeker** | `POST` | `/api/jobs/<id>/save/` | Seeker (JWT) | Toggle save/unsave bookmark on an active job |
| **Seeker** | `POST` | `/api/jobs/<id>/apply/` | Seeker (JWT) | Apply with resume file upload or `use_profile_resume=true` |
| **Seeker** | `GET` | `/api/my-applications/` | Seeker (JWT) | List submitted applications (supports `?status=` filter) |
| **Recruiter** | GET / PUT / PATCH | /api/recruiter/jobs/<id>/ | Owner Recruiter (JWT) | Retrieve or update recruiter's own job opening |
| **Recruiter** | `GET` | `/api/recruiter/applicants/` | Recruiter (JWT) | List applicants for own jobs (`?job=`, `?status=`) |
| **Recruiter** | `PATCH` | `/api/recruiter/applicants/<id>/status/` | Owner Recruiter (JWT) | Update applicant status and recruiter note |

---

## Project Structure

```text
job_portal/
├── accounts/              # CustomUser, CandidateProfile, CompanyProfile, Auth & Email OTP Reset
├── jobs/                  # Job CRUD, Browse/Filter, Applications, Mini-ATS, AJAX Bookmarking
├── api/                   # DRF Serializers, Role Permissions, JWT Views & Swagger URLs
├── job_portal/            # Project settings, root URLs, WSGI/ASGI config
├── templates/             # Bootstrap 5 templates, email templates, custom 404.html & 500.html
├── static/
│   ├── css/style.css      # Theme styling, mobile-first layout, brand mark & skill chip styles
│   └── js/skill_input.js  # Reusable hybrid skill tag/chip picker with autocomplete
├── .env.example           # Environment variables template
├── requirements.txt       # Python dependencies
├── README.md
└── manage.py