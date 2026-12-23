# NexRole — Full-Stack Job & Internship Portal (Web App + REST API)

A full-stack, role-based hiring platform built with **Django 6.1**, **PostgreSQL**, **Bootstrap 5**, and **Django REST Framework (DRF)**. NexRole separates **Job Seeker** and **Recruiter** workflows, includes a recruiter mini-ATS with inline PDF resume preview and bulk status updates, features a hybrid tag/chip skill picker with live autocomplete and auto-creation, sends asynchronous HTML emails with recruiter `Reply-To` headers via Gmail SMTP, supports a 3-step email OTP password reset flow, and exposes JWT-secured REST APIs with interactive **Swagger / OpenAPI documentation**.

> **Live Demo:** `https://nexrole.onrender.com`  
> **Swagger API Docs:** `https://nexrole.onrender.com/api/docs/`

---

## Key Features

### Authentication & Security
- **Custom Role-Based User Model (`AbstractUser`):** Clean separation between `Job Seeker` (`role=0`) and `Recruiter` (`role=1`) accounts with role-scoped views and permissions.
- **Email OTP Forgot Password Flow:** Single-page 3-step reset flow (`Email → 6-Digit OTP → New Password`) using CSPRNG (`secrets`), timing-safe verification (`hmac.compare_digest`), 10-minute expiry, resend option, and 5-attempt lockout.
- **Account Security & Auth UX:** In-profile password change for both Seekers and Recruiters alongside OTP reset links and password visibility toggles on sign-in and registration forms.
- **Production Security Hardening (`if not DEBUG`):** Environment-driven `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SECURE_PROXY_SSL_HEADER`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SECURE_CONTENT_TYPE_NOSNIFF`, and secure session/CSRF cookies.
- **Custom Admin Route & Safe Framing:** Configurable admin URL via `ADMIN_URL` (defaults to `admin/` locally) and `X_FRAME_OPTIONS = 'SAMEORIGIN'` to support recruiter inline PDF resume iframes (`security.W019` intentionally silenced).
- **Environment-Based Secrets:** Sensitive credentials (`SECRET_KEY`, Gmail SMTP App Password, database credentials) managed via `.env` (`load_dotenv()` without `override=True`, so host environment variables take priority).
- **Custom Error Pages:** Branded Bootstrap 5 `404` and standalone `500` error templates.

### Job Seeker Experience
- **Advanced Job Search & Filtering:** Search by title, skill, or company; filter by location, category, job type, work mode, and experience level; sort by newest, highest pay, or nearest deadline.
- **Profile Builder & Hybrid Skill Picker:** Manage bio, profile photo, social links (GitHub, LinkedIn, Portfolio), default PDF/DOC/DOCX resume (max 5 MB), dynamic Experience and Education sections, plus a mobile-friendly tag/chip skill selector with autocomplete and automatic case-insensitive skill creation.
- **One-Click Apply & Duplicate Protection:** Apply using a saved profile resume or upload a custom file, backed by a database-level `UniqueConstraint` to prevent duplicate applications.
- **My Applications Tracker:** Paginated view with status filter pills (`Pending`, `Shortlisted`, `Interview`, `Hired`, `Rejected`), cover note toggle, and recruiter messages.
- **AJAX Saved Jobs & Responsive Navigation:** Instant bookmark/unbookmark toggle using JavaScript `Fetch API` with CSRF protection (`CandidateProfile.saved_jobs`) and full-card click navigation across home, dashboard, browse, and similar openings views.

### Recruiter Mini-ATS
- **Company Branding & Job CRUD:** Manage company profile/logo, post new openings with the hybrid required-skills picker, edit listings, toggle Active/Closed status, and view live applicant counts.
- **Applicant Screening Hub:** Filter applicants by job, skill, status, or experience level with strict database ownership scoping.
- **Bulk Status Updates & Notes:** Gmail-style multi-checkbox status updates with optional interview notes/Meet links.
- **Inline Resume Preview:** Embedded PDF resume viewer (`SAMEORIGIN` iframe) right inside the applicant review screen.
- **Asynchronous HTML Emails with `Reply-To`:** Non-blocking status emails dispatched via `threading.Thread`, `EmailMultiAlternatives`, and Django 6.1 `MAILERS` (Gmail SMTP). Emails are sent from the platform address (`MAIL_SENDER_ADDRESS`, avoiding Django 6.1 `MAILERS` conflict) with RFC-safe `formataddr` `"<Company> via NexRole"` headers and `Reply-To` set to the recruiter's email to prevent SPF/DKIM spoofing while keeping candidate replies routed directly to recruiters.

### REST API & Swagger Docs (`/api/`)
- **JWT Authentication:** Token-based authentication using `djangorestframework-simplejwt` (`Bearer` tokens).
- **Role & Ownership Guards:** Custom DRF permissions (`IsSeeker`, `IsRecruiter`) and queryset ownership scoping (unauthorized cross-account access returns `404`).
- **Safe API Design:** Hard `DELETE` is intentionally disabled on job endpoints to preserve candidate application history; recruiters close listings via `PATCH` with `{"is_active": false}`.
- **Interactive Documentation:** Auto-generated OpenAPI 3 schema and Swagger UI via `drf-spectacular` at `/api/docs/`.

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend** | Python 3.13, Django 6.1, Django ORM |
| **REST API** | Django REST Framework (DRF), SimpleJWT, drf-spectacular (Swagger / OpenAPI) |
| **Frontend** | HTML5, CSS3, Bootstrap 5, Bootstrap Icons, JavaScript (ES6+ / Fetch API) |
| **Email & Config** | Gmail SMTP (`MAILERS`), `email.utils.formataddr`, `threading`, `python-dotenv` |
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
| **Recruiter** | `GET` / `POST` | `/api/recruiter/jobs/` | Recruiter (JWT) | List own posted jobs or create a new job opening |
| **Recruiter** | `GET` / `PUT` / `PATCH` | `/api/recruiter/jobs/<id>/` | Owner Recruiter (JWT) | Retrieve or update own job opening (`min_pay`/`max_pay` validated on partial updates) |
| **Recruiter** | `GET` | `/api/recruiter/applicants/` | Recruiter (JWT) | List applicants for own jobs (`?job=`, `?status=`) |
| **Recruiter** | `PATCH` | `/api/recruiter/applicants/<id>/status/` | Owner Recruiter (JWT) | Update applicant status and recruiter note |

---

## Project Structure

```text
job_portal/
├── accounts/                 # CustomUser, CandidateProfile, CompanyProfile, Auth & Email OTP Reset
├── jobs/                     # Job CRUD, Browse/Filter, Applications, Mini-ATS, AJAX Bookmarking
│   └── management/
│       └── commands/
│           └── seed_data.py  # Demo data seeder (20 categories, in-memory PDF resumes, --clear)
├── api/                      # DRF Serializers, Role Permissions, JWT Views & Swagger URLs
├── job_portal/               # Project settings, root URLs, WSGI/ASGI config
├── templates/                # Bootstrap 5 templates, email templates, custom 404.html & 500.html
├── static/
│   ├── css/style.css         # Theme styling, mobile-first layout, brand mark & skill chip styles
│   └── js/skill_input.js     # Reusable hybrid skill tag/chip picker with autocomplete
├── .env.example              # Environment variables template
├── requirements.txt          # Python dependencies
├── README.md
└── manage.py
```

---

## Local Setup

1. **Clone the repository and enter the project directory:**
   ```bash
   git clone <your-repo-url>
   cd job_portal
   ```

2. **Create and activate a virtual environment:**
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```
   *(On macOS/Linux: `source venv/bin/activate`)*

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Copy `.env.example` to `.env` and fill in your local values (keep `DEBUG=True` and `console.EmailBackend` during local dummy-data testing). Leave `DB_NAME` blank if you want to fall back to SQLite.

5. **Run migrations and create a superuser:**
   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   ```

6. **Seed demo data (optional, recommended for testing):**
   ```bash
   python manage.py seed_data
   ```

7. **Start the development server:**
   ```bash
   python manage.py runserver
   ```
   Visit `http://127.0.0.1:8000/` for the web app and `http://127.0.0.1:8000/api/docs/` for Swagger UI.

---

## Environment Variables

| Variable | Purpose |
| :--- | :--- |
| `SECRET_KEY` | Django cryptographic secret key |
| `DEBUG` | Set `True` locally, `False` in production |
| `ALLOWED_HOSTS` | Comma-separated allowed hostnames |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated trusted HTTP/HTTPS origins |
| `ADMIN_URL` | Admin panel route (e.g., `admin/` locally, custom path in production) |
| `EMAIL_BACKEND` | `django.core.mail.backends.console.EmailBackend` locally; `smtp.EmailBackend` in production |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS` | SMTP server configuration (`smtp.gmail.com`, `587`, `True`) |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Sender email and Gmail 16-character App Password |
| `DEFAULT_FROM_EMAIL` | Fallback formatted sender header (e.g., `"NexRole <you@gmail.com>"`) |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL connection details (leave `DB_NAME` blank for SQLite fallback) |

---

## Demo Data & Test Accounts

The `seed_data` command populates **20 categories, 20 skills, 4 recruiters, 8 job seekers, 18 jobs (active, closed, and expired states), 32 applications across all statuses**, and **in-memory PDF resumes** for testing inline previews.

```bash
# Populate sample data
python manage.py seed_data

# Remove all @nexrole.demo accounts and their related data (preserves superuser)
python manage.py seed_data --clear
```

**Password for all seeded accounts:** `Password@123`

| Role | Email | Suggested Test Flow |
| :--- | :--- | :--- |
| **Recruiter 1** | `hr.techvibe@nexrole.demo` | Dashboard, applicant filters, inline PDF preview, bulk status updates |
| **Recruiter 2** | `careers.finspark@nexrole.demo` | Ownership security check against Recruiter 1's jobs |
| **Seeker (Fresher)** | `aarav_dev@nexrole.demo` | Browse jobs, saved jobs, my applications, Swagger JWT flow |
| **Seeker (Experienced)** | `kabir_fs@nexrole.demo` | Experience/education profile and saved resume apply flow |

*(Tip: Keep `EMAIL_BACKEND` set to `console.EmailBackend` when running bulk status updates against `@nexrole.demo` addresses so emails print in the terminal instead of bouncing.)*

---

## Production Security Check (Local Verification)

Verify Django deployment checks in PowerShell without modifying your local `.env`:

```powershell
$env:DEBUG="False"; $env:EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend"; python manage.py check --deploy; Remove-Item Env:DEBUG, Env:EMAIL_BACKEND
```

Expected output: `System check identified no issues (1 silenced).`