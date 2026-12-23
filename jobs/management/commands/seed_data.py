from datetime import date, timedelta
import random

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.text import slugify

from accounts.models import (
    CandidateProfile,
    CompanyProfile,
    CustomUser,
    Education,
    Experience,
)
from jobs.models import Application, Category, Job, Skill

DEMO_DOMAIN = 'nexrole.demo'
DEMO_PASSWORD = 'Password@123'


# Generate a minimal valid single-page PDF in memory for testing resume previews
def build_sample_pdf(full_name, headline):
    safe_name = full_name.replace('(', '').replace(')', '')
    safe_headline = headline.replace('(', '').replace(')', '')
    stream = (
        f'BT\n/F1 18 Tf\n50 740 Td\n({safe_name}) Tj\n'
        f'/F1 12 Tf\n0 -28 Td\n({safe_headline}) Tj\n'
        f'0 -26 Td\n(Skills: Python, Django, PostgreSQL, REST API, Git) Tj\n'
        f'0 -22 Td\n(Sample PDF resume generated for NexRole system testing.) Tj\nET'
    ).encode('latin-1', errors='ignore')

    objects = [
        b'1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n',
        b'2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n',
        b'3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] '
        b'/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n',
        b'4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n',
        f'5 0 obj\n<< /Length {len(stream)} >>\nstream\n'.encode('latin-1')
        + stream
        + b'\nendstream\nendobj\n',
    ]

    pdf = bytearray(b'%PDF-1.4\n')
    offsets = []
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f'xref\n0 {len(objects) + 1}\n'.encode('latin-1'))
    pdf.extend(b'0000000000 65535 f \n')
    for off in offsets:
        pdf.extend(f'{off:010d} 00000 n \n'.encode('latin-1'))

    pdf.extend(
        f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n'
        f'startxref\n{xref_pos}\n%%EOF\n'.encode('latin-1')
    )
    return bytes(pdf)


# Resolve a valid choice key dynamically from a model field
def pick_choice(model, field_name, preferred=()):
    field = model._meta.get_field(field_name)
    choices = [(str(k), str(v)) for k, v in (field.choices or []) if k not in ('', None)]
    if not choices:
        return preferred[0] if preferred else ''

    for term in preferred:
        term_lower = str(term).lower()
        for key, label in choices:
            if key.lower() == term_lower or term_lower in key.lower() or term_lower in label.lower():
                return key
    return choices[0][0]


class Command(BaseCommand):
    help = 'Seed realistic demo data for NexRole testing (use --clear to remove demo users and their data).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Delete previously seeded @nexrole.demo accounts and their related jobs/applications.',
        )

    def handle(self, *args, **options):
        if options['clear']:
            deleted_count, _ = CustomUser.objects.filter(email__iendswith=f'@{DEMO_DOMAIN}').delete()
            self.stdout.write(self.style.WARNING(f'Removed demo records (total objects deleted: {deleted_count}).'))
            return

        random.seed(42)

        # 1. Seed Categories
        category_names = [
            'Software Development',
            'IT & Technology',
            'Web Development',
            'Mobile Development',
            'Data & AI',
            'DevOps & Cloud',
            'Cybersecurity',
            'QA & Software Testing',
            'UI/UX Design',
            'Graphic & Video Design',
            'Product Management',
            'Digital Marketing',
            'Marketing & Branding',
            'Sales & Business Development',
            'Finance & Accounts',
            'Human Resources (HR)',
            'Operations & Supply Chain',
            'Customer Support',
            'Content Writing & Media',
            'Engineering & Manufacturing',
        ]
        cat_field_names = {f.name for f in Category._meta.get_fields()}
        categories = {}
        for name in category_names:
            defaults = {'slug': slugify(name)} if 'slug' in cat_field_names else {}
            cat, _ = Category.objects.get_or_create(name=name, defaults=defaults)
            categories[name] = cat

        # 2. Seed Skills
        skill_names = [
            'Python', 'Django', 'PostgreSQL', 'Django REST Framework', 'JavaScript',
            'React', 'Bootstrap', 'HTML/CSS', 'SQL', 'Git', 'Docker', 'AWS',
            'Figma', 'UI/UX', 'Machine Learning', 'Power BI', 'Flutter', 'Node.js',
            'Excel', 'SEO',
        ]
        skills = {}
        for name in skill_names:
            skill = Skill.objects.filter(name__iexact=name).first()
            if not skill:
                skill = Skill.objects.create(name=name)
            skills[name] = skill

        # 3. Seed Recruiters & Company Profiles
        recruiters_data = [
            {
                'username': 'techvibe_hr',
                'email': f'hr.techvibe@{DEMO_DOMAIN}',
                'first_name': 'Rohan',
                'last_name': 'Mehta',
                'company_name': 'TechVibe Solutions',
                'industry': 'IT Services & SaaS',
                'location': 'Ahmedabad, Gujarat',
                'website': 'https://techvibe.example.com',
                'description': 'Product-focused software studio building scalable Django and cloud applications.',
            },
            {
                'username': 'finspark_talent',
                'email': f'careers.finspark@{DEMO_DOMAIN}',
                'first_name': 'Priya',
                'last_name': 'Shah',
                'company_name': 'FinSpark Technologies',
                'industry': 'FinTech',
                'location': 'Bengaluru, Karnataka',
                'website': 'https://finspark.example.com',
                'description': 'Fast-growing FinTech startup simplifying UPI analytics and SMB credit workflows.',
            },
            {
                'username': 'cloudkraft_hr',
                'email': f'talent.cloudkraft@{DEMO_DOMAIN}',
                'first_name': 'Arjun',
                'last_name': 'Patel',
                'company_name': 'CloudKraft Systems',
                'industry': 'Cloud & DevOps',
                'location': 'Pune, Maharashtra',
                'website': 'https://cloudkraft.example.com',
                'description': 'Cloud infrastructure and automation partner for high-growth startups.',
            },
            {
                'username': 'pixelnest_hire',
                'email': f'hiring.pixelnest@{DEMO_DOMAIN}',
                'first_name': 'Neha',
                'last_name': 'Kulkarni',
                'company_name': 'PixelNest Studio',
                'industry': 'Design & Digital',
                'location': 'Mumbai, Maharashtra',
                'website': 'https://pixelnest.example.com',
                'description': 'Digital design and growth agency partnering with consumer apps across India.',
            },
        ]

        size_choices = [
            k for k, _ in (CompanyProfile._meta.get_field('company_size').choices or []) if k not in ('', None)
        ]
        recruiters = []
        for idx, rdata in enumerate(recruiters_data):
            user, created = CustomUser.objects.get_or_create(
                username=rdata['username'],
                defaults={
                    'email': rdata['email'],
                    'first_name': rdata['first_name'],
                    'last_name': rdata['last_name'],
                    'role': CustomUser.Role.RECRUITER,
                },
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()

            company, _ = CompanyProfile.objects.get_or_create(
                user=user,
                defaults={'company_name': rdata['company_name']},
            )
            company.company_name = rdata['company_name']
            company.industry = rdata['industry']
            company.location = rdata['location']
            company.website = rdata['website']
            company.description = rdata['description']
            if size_choices:
                company.company_size = size_choices[idx % len(size_choices)]
            company.save()
            recruiters.append(user)

        # 4. Seed Job Seekers, Profiles, Experience & Education
        seekers_data = [
            ('aarav_dev', 'Aarav', 'Desai', 'Ahmedabad, Gujarat', True, ['Python', 'Django', 'PostgreSQL', 'Git', 'Bootstrap']),
            ('diya_data', 'Diya', 'Joshi', 'Surat, Gujarat', True, ['Python', 'SQL', 'Power BI', 'Machine Learning', 'Excel']),
            ('kabir_fs', 'Kabir', 'Verma', 'Bengaluru, Karnataka', False, ['JavaScript', 'React', 'Node.js', 'PostgreSQL', 'Docker']),
            ('ananya_ui', 'Ananya', 'Nair', 'Pune, Maharashtra', True, ['Figma', 'UI/UX', 'HTML/CSS', 'Bootstrap']),
            ('vihaan_api', 'Vihaan', 'Sharma', 'Vadodara, Gujarat', False, ['Python', 'Django', 'Django REST Framework', 'AWS', 'Docker']),
            ('meera_app', 'Meera', 'Iyer', 'Chennai, Tamil Nadu', True, ['Flutter', 'JavaScript', 'Git', 'UI/UX']),
            ('dev_mkt', 'Dev', 'Parmar', 'Rajkot, Gujarat', True, ['SEO', 'Excel', 'Power BI', 'HTML/CSS']),
            ('ishita_ops', 'Ishita', 'Bhatt', 'Mumbai, Maharashtra', False, ['Docker', 'AWS', 'Python', 'PostgreSQL', 'Git']),
        ]

        work_type_intern = pick_choice(Experience, 'work_type', ('intern', 'internship'))
        work_type_full = pick_choice(Experience, 'work_type', ('full', 'full_time'))

        seekers = []
        for idx, (uname, fname, lname, loc, is_fresher, skill_list) in enumerate(seekers_data):
            user, created = CustomUser.objects.get_or_create(
                username=uname,
                defaults={
                    'email': f'{uname}@{DEMO_DOMAIN}',
                    'first_name': fname,
                    'last_name': lname,
                    'role': CustomUser.Role.SEEKER,
                },
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()

            profile, _ = CandidateProfile.objects.get_or_create(user=user)
            profile.phone = f'+91 98765 432{10 + idx}'
            profile.location = loc
            profile.is_fresher = is_fresher
            profile.bio = (
                f'Passionate {"fresher" if is_fresher else "developer"} specializing in '
                f'{", ".join(skill_list[:3])}. Looking for impactful roles.'
            )
            profile.github_url = f'https://github.com/{uname}'
            profile.linkedin_url = f'https://linkedin.com/in/{uname}'

            if not profile.resume:
                pdf_bytes = build_sample_pdf(f'{fname} {lname}', f'{skill_list[0]} & {skill_list[1]} Candidate')
                profile.resume.save(f'{uname}_resume.pdf', ContentFile(pdf_bytes), save=False)

            profile.save()
            profile.skills.set([skills[s] for s in skill_list if s in skills])

            if not profile.educations.exists():
                Education.objects.create(
                    profile=profile,
                    degree='B.Tech in Computer Engineering' if idx % 2 == 0 else 'BCA / B.Sc IT',
                    institution='Gujarat Technological University' if 'Gujarat' in loc else 'State University of Technology',
                    start_year=2022,
                    end_year=2026,
                    grade_or_cgpa=f'{7.8 + (idx % 4) * 0.4:.1f} CGPA',
                )

            if not profile.experiences.exists():
                Experience.objects.create(
                    profile=profile,
                    role_title=f'{skill_list[0]} {"Intern" if is_fresher else "Developer"}',
                    company_name='Startup Labs India',
                    work_type=work_type_intern if is_fresher else work_type_full,
                    start_date=date(2025, 6, 1),
                    end_date=None if not is_fresher else date(2025, 12, 31),
                    is_current=not is_fresher,
                    description=f'Built and tested modules using {", ".join(skill_list[:3])}.',
                )

            seekers.append((user, profile))

        # 5. Seed Jobs & Internships across active, closed, and expired states
        today = timezone.localdate()
        pay_monthly = pick_choice(Job, 'pay_period', ('month', 'monthly', 'stipend'))
        pay_yearly = pick_choice(Job, 'pay_period', ('year', 'yearly', 'annum', 'lpa'))
        pay_unpaid = pick_choice(Job, 'pay_period', ('unpaid',))

        mode_remote = pick_choice(Job, 'work_mode', ('remote',))
        mode_hybrid = pick_choice(Job, 'work_mode', ('hybrid',))
        mode_onsite = pick_choice(Job, 'work_mode', ('on_site', 'onsite', 'office'))

        exp_fresher = pick_choice(Job, 'experience_required', ('fresher', '0', 'entry'))
        exp_junior = pick_choice(Job, 'experience_required', ('1', 'junior', '1_3', '1-2'))
        exp_mid = pick_choice(Job, 'experience_required', ('2', '3', 'mid'))

        jobs_blueprint = [
            ('Junior Python / Django Developer', 'Software Development', 'full_time', mode_hybrid, 'Ahmedabad, Gujarat', exp_fresher, pay_yearly, 400000, 650000, None, False, True, 25, ['Python', 'Django', 'PostgreSQL', 'Git']),
            ('Backend Engineering Intern (Django)', 'Software Development', 'internship', mode_remote, '', exp_fresher, pay_monthly, 12000, 18000, 6, True, True, 20, ['Python', 'Django', 'Django REST Framework', 'SQL']),
            ('React Frontend Developer', 'Web Development', 'full_time', mode_hybrid, 'Bengaluru, Karnataka', exp_junior, pay_yearly, 600000, 900000, None, False, True, 30, ['JavaScript', 'React', 'HTML/CSS', 'Bootstrap']),
            ('Data Analyst Intern', 'Data & AI', 'internship', mode_onsite, 'Ahmedabad, Gujarat', exp_fresher, pay_monthly, 10000, 15000, 3, True, True, 18, ['Python', 'SQL', 'Power BI', 'Excel']),
            ('UI/UX Design Intern', 'UI/UX Design', 'internship', mode_remote, '', exp_fresher, pay_monthly, 8000, 12000, 4, False, True, 15, ['Figma', 'UI/UX', 'HTML/CSS']),
            ('Full-Stack Python Developer', 'Software Development', 'full_time', mode_onsite, 'Pune, Maharashtra', exp_mid, pay_yearly, 800000, 1200000, None, False, True, 28, ['Python', 'Django', 'React', 'PostgreSQL', 'Docker']),
            ('DevOps & Cloud Engineer', 'DevOps & Cloud', 'full_time', mode_hybrid, 'Pune, Maharashtra', exp_junior, pay_yearly, 700000, 1100000, None, False, True, 22, ['Docker', 'AWS', 'Git', 'Python']),
            ('Flutter Mobile App Intern', 'Mobile Development', 'internship', mode_remote, '', exp_fresher, pay_monthly, 10000, 16000, 6, True, True, 19, ['Flutter', 'Git', 'UI/UX']),
            ('REST API Backend Developer', 'IT & Technology', 'full_time', mode_remote, '', exp_junior, pay_yearly, 550000, 850000, None, False, True, 24, ['Python', 'Django REST Framework', 'PostgreSQL', 'Git']),
            ('Machine Learning Intern', 'Data & AI', 'internship', mode_hybrid, 'Bengaluru, Karnataka', exp_fresher, pay_monthly, 15000, 22000, 6, True, True, 17, ['Python', 'Machine Learning', 'SQL']),
            ('Digital Marketing Executive', 'Digital Marketing', 'full_time', mode_onsite, 'Mumbai, Maharashtra', exp_fresher, pay_yearly, 320000, 480000, None, False, True, 21, ['SEO', 'Excel', 'Power BI']),
            ('Node.js API Contractor', 'Web Development', 'contract', mode_remote, '', exp_mid, pay_monthly, 45000, 65000, 4, False, True, 14, ['Node.js', 'JavaScript', 'PostgreSQL', 'Docker']),
            ('Junior Finance & MIS Analyst', 'Finance & Accounts', 'full_time', mode_onsite, 'Ahmedabad, Gujarat', exp_fresher, pay_yearly, 350000, 500000, None, False, True, 26, ['Excel', 'SQL', 'Power BI']),
            ('Product Management Intern', 'Product Management', 'internship', mode_hybrid, 'Mumbai, Maharashtra', exp_fresher, pay_unpaid, None, None, 3, False, True, 12, ['Figma', 'Excel', 'UI/UX']),
            ('Part-Time Web Developer', 'Web Development', 'part_time', mode_remote, '', exp_fresher, pay_monthly, 12000, 18000, None, False, True, 16, ['HTML/CSS', 'Bootstrap', 'JavaScript']),
            ('Senior PostgreSQL & Django Architect', 'Software Development', 'full_time', mode_hybrid, 'Bengaluru, Karnataka', exp_mid, pay_yearly, 1200000, 1800000, None, False, True, 35, ['Python', 'Django', 'PostgreSQL', 'AWS', 'Docker']),
            ('QA & Automation Intern (Closed Role)', 'QA & Software Testing', 'internship', mode_onsite, 'Pune, Maharashtra', exp_fresher, pay_monthly, 10000, 14000, 6, False, False, 10, ['Python', 'Git', 'SQL']),
            ('Legacy Frontend Role (Expired Deadline)', 'UI/UX Design', 'full_time', mode_remote, '', exp_junior, pay_yearly, 450000, 600000, None, False, True, -5, ['HTML/CSS', 'JavaScript', 'Bootstrap']),
        ]

        created_jobs = []
        for idx, item in enumerate(jobs_blueprint):
            (
                title, cat_name, job_type, work_mode, location, exp_req,
                pay_period, min_pay, max_pay, duration, has_ppo, is_active,
                deadline_offset, req_skills,
            ) = item
            recruiter = recruiters[idx % len(recruiters)]

            job, _ = Job.objects.get_or_create(
                recruiter=recruiter,
                title=title,
                defaults={
                    'category': categories[cat_name],
                    'job_type': pick_choice(Job, 'job_type', (job_type,)),
                    'work_mode': work_mode,
                    'location': location,
                    'experience_required': exp_req,
                    'openings': (idx % 4) + 1,
                    'pay_period': pay_period,
                    'min_pay': min_pay,
                    'max_pay': max_pay,
                    'duration_months': duration,
                    'has_ppo': has_ppo,
                    'deadline': today + timedelta(days=deadline_offset),
                    'is_active': is_active,
                    'description': (
                        f'We are hiring a {title} to join our {cat_name} team.\n\n'
                        f'Key Responsibilities:\n'
                        f'- Build and maintain clean, well-tested features using {", ".join(req_skills)}.\n'
                        f'- Collaborate with product, design, and backend teammates.\n'
                        f'- Participate in code reviews and weekly sprint demos.\n\n'
                        f'Perks:\n'
                        f'- Mentorship from senior engineers, flexible work culture, and fast career growth.'
                    ),
                },
            )
            job.skills_required.set([skills[s] for s in req_skills if s in skills])
            created_jobs.append(job)

        # 6. Seed Applications across all statuses + Saved Jobs
        statuses = [
            pick_choice(Application, 'status', ('pending',)),
            pick_choice(Application, 'status', ('shortlisted',)),
            pick_choice(Application, 'status', ('interview',)),
            pick_choice(Application, 'status', ('hired',)),
            pick_choice(Application, 'status', ('rejected',)),
        ]
        recruiter_notes = {
            statuses[0]: '',
            statuses[1]: 'Strong project portfolio. Shortlisted for technical round.',
            statuses[2]: 'Interview scheduled for Friday at 4:00 PM IST. Meet link: https://meet.google.com/abc-defg-hij',
            statuses[3]: 'Congratulations! Offer letter has been sent to your registered email.',
            statuses[4]: 'Thank you for applying. We moved ahead with candidates matching higher experience.',
        }

        active_jobs = [j for j in created_jobs if j.is_active and (not j.deadline or j.deadline >= today)]
        app_created_count = 0

        for s_idx, (seeker, profile) in enumerate(seekers):
            selected_jobs = [active_jobs[(s_idx * 2 + j) % len(active_jobs)] for j in range(4)]
            for a_idx, job in enumerate(selected_jobs):
                status_val = statuses[(s_idx + a_idx) % len(statuses)]
                app, created = Application.objects.get_or_create(
                    job=job,
                    applicant=seeker,
                    defaults={
                        'status': status_val,
                        'cover_note': f'Hi team, I have hands-on experience relevant to {job.title} and would love to contribute.',
                        'recruiter_note': recruiter_notes.get(status_val, ''),
                    },
                )
                if created:
                    if not app.resume:
                        pdf_bytes = build_sample_pdf(seeker.get_full_name(), f'Application for {job.title}')
                        app.resume.save(f'{seeker.username}_job_{job.pk}.pdf', ContentFile(pdf_bytes), save=True)
                    app_created_count += 1

            if hasattr(profile, 'saved_jobs'):
                saved_sample = [active_jobs[(s_idx + k) % len(active_jobs)] for k in range(3)]
                profile.saved_jobs.add(*saved_sample)

        self.stdout.write(self.style.SUCCESS(
            f'Seed complete! Categories: {len(categories)} | Skills: {len(skills)} | '
            f'Recruiters: {len(recruiters)} | Seekers: {len(seekers)} | '
            f'Jobs: {len(created_jobs)} | New Applications: {app_created_count}'
        ))
        self.stdout.write(f'Demo password for all seeded accounts: {DEMO_PASSWORD}')