from django.shortcuts import redirect, render, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, F
from accounts.models import CustomUser, CandidateProfile
from .forms import JobForm, ApplicationForm
from .models import Job, Application, Category, Skill
from django.core.paginator import Paginator
from django.core.files.base import ContentFile
from django.db import IntegrityError
from django.utils import timezone
import os
import threading
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.http import url_has_allowed_host_and_scheme
from django.http import JsonResponse
from email.utils import formataddr

# Restrict access to recruiters only
def is_recruiter(user):
    return user.role == CustomUser.Role.RECRUITER

# List recruiter's posted jobs with search, filters, and pagination
@login_required
def my_jobs_view(request):
    if not is_recruiter(request.user):
        messages.warning(request, 'Only recruiters can manage job postings.')
        return redirect('seeker_dashboard')

    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('q', '').strip()
    job_type = request.GET.get('job_type', '').strip()

    base_qs = Job.objects.filter(recruiter=request.user)

    # Counts for top status pills (independent of search)
    all_count = base_qs.count()
    active_count = base_qs.filter(is_active=True).count()
    closed_count = base_qs.filter(is_active=False).count()

    # Apply filters on queryset
    jobs_qs = base_qs.select_related('category').annotate(
        applicant_count=Count('applications')
    ).order_by('-created_at')

    if status_filter == 'active':
        jobs_qs = jobs_qs.filter(is_active=True)
    elif status_filter == 'closed':
        jobs_qs = jobs_qs.filter(is_active=False)
    else:
        status_filter = 'all'

    if search_query:
        jobs_qs = jobs_qs.filter(
            Q(title__icontains=search_query) |
            Q(location__icontains=search_query) |
            Q(category__name__icontains=search_query)
        )

    if job_type:
        jobs_qs = jobs_qs.filter(job_type=job_type)

    # Paginate results (10 jobs per page)
    paginator = Paginator(jobs_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'jobs': page_obj,
        'page_obj': page_obj,
        'status_filter': status_filter,
        'search_query': search_query,
        'job_type': job_type,
        'job_type_choices': Job.JOB_TYPE_CHOICES,
        'all_count': all_count,
        'active_count': active_count,
        'closed_count': closed_count,
    }
    return render(request, 'jobs/my_jobs.html', context)

# Publish a new job or internship opening
@login_required
def post_job_view(request):
    if not is_recruiter(request.user):
        messages.warning(request, 'Only recruiters can post jobs.')
        return redirect('seeker_dashboard')

    if request.method == 'POST':
        form = JobForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.recruiter = request.user
            job.save()
            # Save ManyToMany skills after the job instance has an ID
            form.save_m2m()
            messages.success(request, f'"{job.title}" has been published successfully!')
            return redirect('my_jobs')
    else:
        form = JobForm()

    all_skills = list(Skill.objects.order_by('name').values_list('name', flat=True))
    return render(request, 'jobs/job_form.html', {
        'form': form,
        'is_edit': False,
        'all_skills': all_skills,
    })


# Edit an existing job owned by the logged-in recruiter
@login_required
def edit_job_view(request, pk):
    if not is_recruiter(request.user):
        messages.warning(request, 'Only recruiters can edit jobs.')
        return redirect('seeker_dashboard')

    job = get_object_or_404(Job, pk=pk, recruiter=request.user)

    if request.method == 'POST':
        form = JobForm(request.POST, instance=job)
        if form.is_valid():
            form.save()
            messages.success(request, f'"{job.title}" updated successfully.')
            return redirect('my_jobs')
    else:
        form = JobForm(instance=job)

    all_skills = list(Skill.objects.order_by('name').values_list('name', flat=True))
    return render(request, 'jobs/job_form.html', {
        'form': form,
        'job': job,
        'is_edit': True,
        'all_skills': all_skills,
    })

# Close or reopen a job opening safely via POST
@login_required
def toggle_job_status_view(request, pk):
    if request.method == 'POST' and is_recruiter(request.user):
        job = get_object_or_404(Job, pk=pk, recruiter=request.user)
        job.is_active = not job.is_active
        job.save(update_fields=['is_active', 'updated_at'])

        state_label = 'reopened' if job.is_active else 'closed'
        messages.info(request, f'"{job.title}" has been {state_label}.')

    # Redirect back to whichever page triggered the toggle
    next_page = request.POST.get('next', 'my_jobs')
    if next_page not in ('recruiter_dashboard', 'my_jobs'):
        next_page = 'my_jobs'
    return redirect(next_page)


# Permanently delete a job owned by the logged-in recruiter
@login_required
def delete_job_view(request, pk):
    if request.method == 'POST' and is_recruiter(request.user):
        job = get_object_or_404(Job, pk=pk, recruiter=request.user)
        title = job.title
        job.delete()
        messages.info(request, f'"{title}" was deleted.')

    next_page = request.POST.get('next', 'my_jobs')
    if next_page not in ('recruiter_dashboard', 'my_jobs'):
        next_page = 'my_jobs'
    return redirect(next_page)

# Public Browse Jobs page with search, multi-filter sidebar/drawer, sorting, and pagination
def browse_jobs_view(request):
    today = timezone.localdate()

    # Only show active jobs whose deadline has not passed
    jobs_qs = Job.objects.filter(is_active=True).filter(
        Q(deadline__isnull=True) | Q(deadline__gte=today)
    ).select_related(
        'category', 'recruiter', 'recruiter__company_profile'
    ).prefetch_related('skills_required')

    # Read query parameters safely
    search_query = request.GET.get('q', '').strip()
    location_query = request.GET.get('location', '').strip()
    selected_category = request.GET.get('category', '').strip()
    selected_job_type = request.GET.get('job_type', '').strip()
    selected_work_mode = request.GET.get('work_mode', '').strip()
    selected_experience = request.GET.get('experience', '').strip()
    sort_by = request.GET.get('sort', 'newest').strip()

    if search_query:
        jobs_qs = jobs_qs.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(recruiter__company_profile__company_name__icontains=search_query) |
            Q(skills_required__name__icontains=search_query) |
            Q(category__name__icontains=search_query)
        ).distinct()

    if location_query:
        if location_query.lower() == 'remote':
            jobs_qs = jobs_qs.filter(
                Q(work_mode='remote') | Q(location__icontains=location_query)
            )
        else:
            jobs_qs = jobs_qs.filter(location__icontains=location_query)

    if selected_category.isdigit():
        jobs_qs = jobs_qs.filter(category_id=int(selected_category))
    else:
        selected_category = ''

    valid_job_types = {choice[0] for choice in Job.JOB_TYPE_CHOICES}
    if selected_job_type in valid_job_types:
        jobs_qs = jobs_qs.filter(job_type=selected_job_type)
    else:
        selected_job_type = ''

    valid_work_modes = {choice[0] for choice in Job.WORK_MODE_CHOICES}
    if selected_work_mode in valid_work_modes:
        jobs_qs = jobs_qs.filter(work_mode=selected_work_mode)
    else:
        selected_work_mode = ''

    valid_experiences = {choice[0] for choice in Job.EXPERIENCE_CHOICES}
    if selected_experience in valid_experiences:
        jobs_qs = jobs_qs.filter(experience_required=selected_experience)
    else:
        selected_experience = ''

    # Apply sorting
    if sort_by == 'pay_high':
        jobs_qs = jobs_qs.order_by(F('max_pay').desc(nulls_last=True), F('min_pay').desc(nulls_last=True), '-created_at')
    elif sort_by == 'deadline':
        jobs_qs = jobs_qs.order_by(F('deadline').asc(nulls_last=True), '-created_at')
    else:
        sort_by = 'newest'
        jobs_qs = jobs_qs.order_by('-created_at')

    # Paginate (10 jobs per page) and preserve active filters across pages
    paginator = Paginator(jobs_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    query_params = request.GET.copy()
    query_params.pop('page', None)

    # Track jobs already applied to by the logged-in seeker
    applied_job_ids = set()
    if request.user.is_authenticated and request.user.role == CustomUser.Role.SEEKER:
        applied_job_ids = set(
            Application.objects.filter(applicant=request.user).values_list('job_id', flat=True)
        )

    has_active_filters = any([
        search_query, location_query, selected_category,
        selected_job_type, selected_work_mode, selected_experience,
    ])

    # Track which jobs the logged-in seeker has already bookmarked
    saved_job_ids = set()
    if request.user.is_authenticated and not is_recruiter(request.user):
        profile = CandidateProfile.objects.filter(user=request.user).first()
        if profile:
            saved_job_ids = set(profile.saved_jobs.values_list('pk', flat=True))

    context = {
        'jobs': page_obj,
        'page_obj': page_obj,
        'total_results': paginator.count,
        'categories': Category.objects.all(),
        'job_type_choices': Job.JOB_TYPE_CHOICES,
        'work_mode_choices': Job.WORK_MODE_CHOICES,
        'experience_choices': Job.EXPERIENCE_CHOICES,
        'search_query': search_query,
        'location_query': location_query,
        'selected_category': selected_category,
        'selected_job_type': selected_job_type,
        'selected_work_mode': selected_work_mode,
        'selected_experience': selected_experience,
        'sort_by': sort_by,
        'query_string': query_params.urlencode(),
        'has_active_filters': has_active_filters,
        'applied_job_ids': applied_job_ids,
        'saved_job_ids': saved_job_ids,
    }
    return render(request, 'jobs/browse_jobs.html', context)


# Job Detail page + Apply with Resume handler
def job_detail_view(request, pk):
    job = get_object_or_404(
        Job.objects.select_related('category', 'recruiter', 'recruiter__company_profile')
        .prefetch_related('skills_required'),
        pk=pk,
    )

    today = timezone.localdate()
    is_expired = bool(job.deadline and job.deadline < today)
    can_apply = job.is_active and not is_expired

    existing_application = None
    candidate_profile = None
    has_profile_resume = False
    apply_form = None

    is_seeker = (
        request.user.is_authenticated
        and request.user.role == CustomUser.Role.SEEKER
        and not request.user.is_superuser
    )

    if is_seeker:
        candidate_profile, _ = CandidateProfile.objects.get_or_create(user=request.user)
        has_profile_resume = bool(candidate_profile.resume)
        existing_application = Application.objects.filter(
            job=job, applicant=request.user
        ).first()

        if request.method == 'POST':
            if not can_apply:
                messages.warning(request, 'This job is no longer accepting applications.')
                return redirect('job_detail', pk=job.pk)

            if existing_application:
                messages.info(request, 'You have already applied to this role.')
                return redirect('job_detail', pk=job.pk)

            apply_form = ApplicationForm(
                request.POST, request.FILES, has_profile_resume=has_profile_resume
            )
            if apply_form.is_valid():
                application = apply_form.save(commit=False)
                application.job = job
                application.applicant = request.user

                # Copy default profile resume into application if user opted to reuse it
                if not apply_form.cleaned_data.get('resume'):
                    try:
                        with candidate_profile.resume.open('rb') as resume_file:
                            filename = os.path.basename(candidate_profile.resume.name)
                            application.resume.save(
                                filename, ContentFile(resume_file.read()), save=False
                            )
                    except (FileNotFoundError, ValueError):
                        messages.error(request, 'Saved profile resume was not found. Please upload a fresh file.')
                        return redirect('job_detail', pk=job.pk)

                try:
                    application.save()
                    messages.success(request, f'Application submitted for "{job.title}"!')
                    return redirect('job_detail', pk=job.pk)
                except IntegrityError:
                    messages.info(request, 'You have already applied to this role.')
                    return redirect('job_detail', pk=job.pk)
        else:
            apply_form = ApplicationForm(has_profile_resume=has_profile_resume)

    elif request.method == 'POST':
        if not request.user.is_authenticated:
            messages.info(request, 'Please sign in as a Job Seeker to apply.')
            return redirect('login')
        messages.warning(request, 'Only Job Seeker accounts can apply for jobs.')
        return redirect('job_detail', pk=job.pk)

    # Similar active openings in the same category or job type
    similar_jobs = Job.objects.filter(is_active=True).exclude(pk=job.pk).select_related(
        'recruiter', 'recruiter__company_profile'
    )
    if job.category:
        similar_jobs = similar_jobs.filter(category=job.category)
    similar_jobs = similar_jobs.order_by('-created_at')[:3]

    # Check whether the logged-in seeker has bookmarked this job
    is_saved = False
    if request.user.is_authenticated and not is_recruiter(request.user):
        profile = CandidateProfile.objects.filter(user=request.user).first()
        if profile:
            is_saved = profile.saved_jobs.filter(pk=job.pk).exists()

    context = {
        'job': job,
        'is_seeker': is_seeker,
        'is_owner': request.user.is_authenticated and job.recruiter == request.user,
        'is_expired': is_expired,
        'can_apply': can_apply,
        'existing_application': existing_application,
        'candidate_profile': candidate_profile,
        'has_profile_resume': has_profile_resume,
        'apply_form': apply_form,
        'applicant_count': job.applications.count(),
        'similar_jobs': similar_jobs,
        'is_saved': is_saved,
    }
    return render(request, 'jobs/job_detail.html', context)

# Helper to send a personalized HTML status update email in a background thread
def send_status_email(application):
    candidate = application.applicant
    if not candidate.email:
        return

    try:
        company_name = application.job.recruiter.company_profile.company_name
    except Exception:
        company_name = application.job.recruiter.username

    candidate_name = candidate.get_full_name() or candidate.username
    recruiter_email = (application.job.recruiter.email or "").strip()

    subject = f"Application Update: {application.job.title} at {company_name}"
    sender_email = getattr(settings, "MAIL_SENDER_ADDRESS", "")
    from_email = (
        formataddr((f"{company_name} via NexRole", sender_email))
        if sender_email
        else settings.DEFAULT_FROM_EMAIL
    )
    
    recipient_list = [candidate.email]
    reply_to = [recruiter_email] if recruiter_email else None

    html_content = render_to_string("emails/status_update_email.html", {
        "candidate_name": candidate_name,
        "job_title": application.job.title,
        "company_name": company_name,
        "status": application.status,
        "status_label": application.get_status_display(),
        "recruiter_note": application.recruiter_note,
    })

    text_content = (
        f"Hi {candidate_name}, your application status for {application.job.title} "
        f"at {company_name} has been updated to {application.get_status_display()}."
    )

    msg = EmailMultiAlternatives(
        subject=subject,
        body=text_content,
        from_email=from_email,
        to=recipient_list,
        reply_to=reply_to,
    )
    msg.attach_alternative(html_content, "text/html")

    # Dispatch email asynchronously so bulk status updates do not block the browser
    threading.Thread(
        target=msg.send,
        kwargs={"fail_silently": True},
        daemon=True,
    ).start()
    
# Recruiter Applicants Hub with job, status, skill, experience filters, and pagination
@login_required
def recruiter_applicants_view(request):
    if not is_recruiter(request.user):
        messages.warning(request, 'Only recruiters can view received applications.')
        return redirect('seeker_dashboard')

    base_qs = Application.objects.filter(job__recruiter=request.user)

    selected_job = request.GET.get('job', '').strip()
    selected_status = request.GET.get('status', 'all').strip()
    selected_skill = request.GET.get('skill', '').strip()
    selected_level = request.GET.get('level', '').strip()
    search_query = request.GET.get('q', '').strip()

    # Scope status counts to the selected job when a job filter is active
    status_count_base = base_qs
    if selected_job.isdigit():
        status_count_base = status_count_base.filter(job_id=int(selected_job))
    else:
        selected_job = ''

    status_counts = {
        'all': status_count_base.count(),
        'pending': status_count_base.filter(status='pending').count(),
        'shortlisted': status_count_base.filter(status='shortlisted').count(),
        'interview': status_count_base.filter(status='interview').count(),
        'hired': status_count_base.filter(status='hired').count(),
        'rejected': status_count_base.filter(status='rejected').count(),
    }

    apps_qs = status_count_base.select_related(
        'job', 'applicant', 'applicant__candidate_profile'
    ).prefetch_related(
        'applicant__candidate_profile__skills'
    ).order_by('-applied_at')

    valid_statuses = {choice[0] for choice in Application.STATUS_CHOICES}
    if selected_status in valid_statuses:
        apps_qs = apps_qs.filter(status=selected_status)
    else:
        selected_status = 'all'

    if selected_skill.isdigit():
        apps_qs = apps_qs.filter(applicant__candidate_profile__skills__id=int(selected_skill))
    else:
        selected_skill = ''

    if selected_level == 'fresher':
        apps_qs = apps_qs.filter(applicant__candidate_profile__is_fresher=True)
    elif selected_level == 'experienced':
        apps_qs = apps_qs.filter(applicant__candidate_profile__is_fresher=False)
    else:
        selected_level = ''

    if search_query:
        apps_qs = apps_qs.filter(
            Q(applicant__first_name__icontains=search_query) |
            Q(applicant__last_name__icontains=search_query) |
            Q(applicant__username__icontains=search_query) |
            Q(applicant__email__icontains=search_query) |
            Q(applicant__candidate_profile__location__icontains=search_query) |
            Q(job__title__icontains=search_query)
        ).distinct()

    paginator = Paginator(apps_qs, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    query_params = request.GET.copy()
    query_params.pop('page', None)

    has_active_filters = any([selected_job, selected_skill, selected_level, search_query])

    context = {
        'applications': page_obj,
        'page_obj': page_obj,
        'total_results': paginator.count,
        'recruiter_jobs': Job.objects.filter(recruiter=request.user).order_by('-created_at'),
        'skills': Skill.objects.all(),
        'status_choices': Application.STATUS_CHOICES,
        'status_counts': status_counts,
        'selected_job': selected_job,
        'selected_status': selected_status,
        'selected_skill': selected_skill,
        'selected_level': selected_level,
        'search_query': search_query,
        'query_string': query_params.urlencode(),
        'has_active_filters': has_active_filters,
    }
    return render(request, 'jobs/recruiter_applicants.html', context)


# Bulk update selected applications and optionally send HTML email notifications
@login_required
def bulk_update_applications_view(request):
    if request.method != 'POST' or not is_recruiter(request.user):
        return redirect('recruiter_applicants')

    raw_ids = set(request.POST.getlist('application_ids'))
    app_ids = [int(i) for i in raw_ids if i.isdigit()]
    new_status = request.POST.get('bulk_status', '').strip()
    recruiter_note = request.POST.get('recruiter_note', '').strip()
    send_email = request.POST.get('send_email') == 'on'
    next_url = request.POST.get('next', '')

    def redirect_back():
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
            return redirect(next_url)
        return redirect('recruiter_applicants')

    valid_statuses = {choice[0] for choice in Application.STATUS_CHOICES}
    if not app_ids:
        messages.warning(request, 'Please select at least one candidate first.')
        return redirect_back()

    if new_status not in valid_statuses:
        messages.error(request, 'Please choose a valid status to apply.')
        return redirect_back()

    # Restrict updates to applications belonging to the logged-in recruiter's jobs
    selected_apps = list(
        Application.objects.filter(
            pk__in=app_ids,
            job__recruiter=request.user,
        ).select_related('job', 'job__recruiter', 'job__recruiter__company_profile', 'applicant')
    )

    if not selected_apps:
        messages.warning(request, 'No matching applications were found to update.')
        return redirect_back()

    for app in selected_apps:
        app.status = new_status
        if recruiter_note:
            app.recruiter_note = recruiter_note
        app.save(update_fields=['status', 'recruiter_note', 'updated_at'])

        if send_email:
            send_status_email(app)

    status_label = dict(Application.STATUS_CHOICES).get(new_status, new_status)
    email_suffix = ' and email notifications sent' if send_email else ''
    messages.success(
        request,
        f'Updated {len(selected_apps)} candidate(s) to "{status_label}"{email_suffix}.',
    )
    return redirect_back()


# Candidate detail page with full profile, inline PDF resume preview, and individual status update
@login_required
def application_detail_view(request, pk):
    if not is_recruiter(request.user):
        messages.warning(request, 'Only recruiters can view candidate applications.')
        return redirect('seeker_dashboard')

    application = get_object_or_404(
        Application.objects.select_related(
            'job', 'job__recruiter', 'job__recruiter__company_profile',
            'applicant', 'applicant__candidate_profile',
        ).prefetch_related(
            'applicant__candidate_profile__skills',
            'applicant__candidate_profile__experiences',
            'applicant__candidate_profile__educations',
        ),
        pk=pk,
        job__recruiter=request.user,
    )

    if request.method == 'POST':
        new_status = request.POST.get('status', '').strip()
        recruiter_note = request.POST.get('recruiter_note', '').strip()
        send_email = request.POST.get('send_email') == 'on'

        valid_statuses = {choice[0] for choice in Application.STATUS_CHOICES}
        if new_status not in valid_statuses:
            messages.error(request, 'Invalid status selected.')
            return redirect('application_detail', pk=application.pk)

        application.status = new_status
        application.recruiter_note = recruiter_note
        application.save(update_fields=['status', 'recruiter_note', 'updated_at'])

        if send_email:
            send_status_email(application)

        email_suffix = ' and email notification sent' if send_email else ''
        messages.success(
            request,
            f'Status updated to "{application.get_status_display()}"{email_suffix}.',
        )
        return redirect('application_detail', pk=application.pk)

    candidate_profile = getattr(application.applicant, 'candidate_profile', None)
    is_pdf_resume = bool(
        application.resume and application.resume.name.lower().endswith('.pdf')
    )

    context = {
        'application': application,
        'candidate_profile': candidate_profile,
        'status_choices': Application.STATUS_CHOICES,
        'is_pdf_resume': is_pdf_resume,
    }
    return render(request, 'jobs/application_detail.html', context)

# Seeker My Applications page with status counts, filters, recruiter notes, and pagination
@login_required
def my_applications_view(request):
    if is_recruiter(request.user):
        messages.warning(request, 'Recruiters can track candidates from the Applicants page.')
        return redirect('recruiter_applicants')

    base_qs = Application.objects.filter(applicant=request.user)

    selected_status = request.GET.get('status', 'all').strip()
    search_query = request.GET.get('q', '').strip()

    status_counts = {
        'all': base_qs.count(),
        'pending': base_qs.filter(status='pending').count(),
        'shortlisted': base_qs.filter(status='shortlisted').count(),
        'interview': base_qs.filter(status='interview').count(),
        'hired': base_qs.filter(status='hired').count(),
        'rejected': base_qs.filter(status='rejected').count(),
    }

    apps_qs = base_qs.select_related(
        'job', 'job__recruiter', 'job__recruiter__company_profile'
    ).order_by('-applied_at')

    valid_statuses = {choice[0] for choice in Application.STATUS_CHOICES}
    if selected_status in valid_statuses:
        apps_qs = apps_qs.filter(status=selected_status)
    else:
        selected_status = 'all'

    if search_query:
        apps_qs = apps_qs.filter(
            Q(job__title__icontains=search_query) |
            Q(job__location__icontains=search_query) |
            Q(job__recruiter__company_profile__company_name__icontains=search_query) |
            Q(job__recruiter__username__icontains=search_query)
        ).distinct()

    paginator = Paginator(apps_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    query_params = request.GET.copy()
    query_params.pop('page', None)

    context = {
        'applications': page_obj,
        'page_obj': page_obj,
        'total_results': paginator.count,
        'status_counts': status_counts,
        'selected_status': selected_status,
        'search_query': search_query,
        'query_string': query_params.urlencode(),
    }
    return render(request, 'jobs/my_applications.html', context)


# Toggle bookmark state using CandidateProfile.saved_jobs (supports AJAX and normal POST)
@login_required
def toggle_save_job_view(request, pk):
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    if request.method != 'POST':
        if is_ajax:
            return JsonResponse({'error': 'POST request required.'}, status=405)
        return redirect('job_detail', pk=pk)

    if is_recruiter(request.user):
        if is_ajax:
            return JsonResponse({'error': 'Only job seekers can save jobs.'}, status=403)
        messages.warning(request, 'Only job seekers can bookmark jobs.')
        return redirect('recruiter_dashboard')

    job = get_object_or_404(Job, pk=pk)
    profile, _ = CandidateProfile.objects.get_or_create(user=request.user)

    if profile.saved_jobs.filter(pk=job.pk).exists():
        profile.saved_jobs.remove(job)
        is_saved = False
        msg_text = 'Job removed from your saved list.'
    else:
        # Prevent bookmarking closed jobs while still allowing users to unsave them
        if not job.is_active:
            if is_ajax:
                return JsonResponse({'error': 'Closed jobs cannot be saved.'}, status=400)
            messages.warning(request, 'This job is closed and cannot be saved.')
            return redirect('job_detail', pk=job.pk)

        profile.saved_jobs.add(job)
        is_saved = True
        msg_text = 'Job saved successfully.'

    saved_count = profile.saved_jobs.count()

    if is_ajax:
        return JsonResponse({
            'saved': is_saved,
            'saved_count': saved_count,
            'message': msg_text,
        })

    messages.success(request, msg_text)
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect('job_detail', pk=job.pk)


# Seeker Saved Jobs page using CandidateProfile.saved_jobs with search and pagination
@login_required
def saved_jobs_view(request):
    if is_recruiter(request.user):
        messages.warning(request, 'Only job seekers have a saved jobs list.')
        return redirect('recruiter_dashboard')

    profile, _ = CandidateProfile.objects.get_or_create(user=request.user)
    search_query = request.GET.get('q', '').strip()

    saved_qs = profile.saved_jobs.select_related(
        'recruiter', 'recruiter__company_profile', 'category'
    ).prefetch_related('skills_required').order_by('-created_at')

    total_saved = saved_qs.count()

    if search_query:
        saved_qs = saved_qs.filter(
            Q(title__icontains=search_query) |
            Q(location__icontains=search_query) |
            Q(recruiter__company_profile__company_name__icontains=search_query) |
            Q(recruiter__username__icontains=search_query)
        ).distinct()

    paginator = Paginator(saved_qs, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Flag saved jobs the seeker has already applied to
    page_job_ids = [job.pk for job in page_obj]
    applied_job_ids = set(
        Application.objects.filter(
            applicant=request.user,
            job_id__in=page_job_ids,
        ).values_list('job_id', flat=True)
    )

    query_params = request.GET.copy()
    query_params.pop('page', None)

    context = {
        'saved_jobs': page_obj,
        'page_obj': page_obj,
        'total_saved': total_saved,
        'total_results': paginator.count,
        'applied_job_ids': applied_job_ids,
        'search_query': search_query,
        'query_string': query_params.urlencode(),
    }
    return render(request, 'jobs/saved_jobs.html', context)