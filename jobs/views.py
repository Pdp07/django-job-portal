from django.shortcuts import redirect, render, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from accounts.models import CustomUser
from .forms import JobForm
from .models import Job
from django.core.paginator import Paginator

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

    return render(request, 'jobs/job_form.html', {'form': form, 'is_edit': False})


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

    return render(request, 'jobs/job_form.html', {'form': form, 'job': job, 'is_edit': True})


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