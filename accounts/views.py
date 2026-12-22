from django.shortcuts import redirect, render, get_object_or_404
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash, get_user_model
from django.db.models import Count
from jobs.models import Category, Job, Application, Skill
from .forms import (
    CandidateProfileForm,
    CompanyProfileForm,
    EducationForm,
    ExperienceForm,
    StyledPasswordChangeForm,
    UserLoginForm,
    UserNameForm,
    UserRegisterForm,
)
from .models import CandidateProfile, CompanyProfile, CustomUser, Education, Experience
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
import hmac
import secrets
import threading
import time

# Redirect users to their role-specific landing page
def get_role_redirect(user):
    if user.is_superuser or user.is_staff:
        return redirect('admin:index')
    if user.role == CustomUser.Role.RECRUITER:
        return redirect('recruiter_dashboard')
    return redirect('seeker_dashboard')  # Will switch to seeker_dashboard next

# Render the home page with live stats, categories, and latest jobs
def home_view(request):

    # Send logged-in recruiters directly to their dashboard
    if request.user.is_authenticated and request.user.role == CustomUser.Role.RECRUITER and not request.user.is_superuser:
        return redirect('recruiter_dashboard')

    # Fetch latest 6 active jobs with related recruiter, company, and category
    latest_jobs = Job.objects.filter(is_active=True).select_related(
        'recruiter', 'recruiter__company_profile', 'category'
    )[:6]

    # Fetch top 8 categories with total job count for each category
    categories = Category.objects.annotate(job_count=Count('jobs'))[:8]

    # Prepare context data for the template
    context = {
        'latest_jobs': latest_jobs,
        'categories': categories,
        'total_jobs': Job.objects.filter(is_active=True).count(),
        'total_companies': CompanyProfile.objects.count(),
        'total_candidates': CandidateProfile.objects.count(),
    }
    return render(request, 'home.html', context)

# Handle new user registration and automatic profile creation
def register_view(request):
    # Redirect already logged-in users to home
    if request.user.is_authenticated:
        return get_role_redirect(request.user)

    form = None
    if request.method == "POST":
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()

            # Create matching profile based on selected role
            if user.role == CustomUser.Role.RECRUITER:
                CompanyProfile.objects.create(user=user, company_name=f"{user.username}'s Company")
            else:
                CandidateProfile.objects.create(user=user)
        
            # Log the user in right after registration
            login(request, user)
            messages.success(request, f'Welcome to NexRole, {user.username}! Your account is ready.')
            # Redirect based on user role
            return get_role_redirect(user)
    else:
        form = UserRegisterForm()
        
    return render(request, "accounts/register.html", {"form" : form})

# Handle user login using email and password
def login_view(request):
    # Redirect already logged-in users
    if request.user.is_authenticated:
        return get_role_redirect(request.user)

    form = None
    if request.method == "POST":
        form = UserLoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email'].strip().lower()
            password = form.cleaned_data['password']

            # Find user by email
            user_obj = CustomUser.objects.filter(email__iexact=email).first()
            user = None

            if user_obj:
                # Authenticate using the matched user's username and password
                user = authenticate(request, username=user_obj.username, password=password)
            
            if user is not None:
                login(request, user)
                messages.success(request, f'Welcome back, {user.username}!')

                # Redirect based on user role
                return get_role_redirect(user)

            else:
                form.add_error(None, 'Invalid email address or password.')
    else:
        form = UserLoginForm()

    return render(request, 'accounts/login.html', {'form': form})

# Log out the current user safely via POST request
def logout_view(request):
    if request.method == 'POST':
        logout(request)
        messages.info(request, 'You have been logged out successfully.')
    return redirect('home')

# Display recruiter workspace with job stats and posted openings
@login_required
def recruiter_dashboard_view(request):
    # Restrict access to recruiters only
    if request.user.role != CustomUser.Role.RECRUITER:
        messages.warning(request, 'This dashboard is only accessible to recruiters.')
        return get_role_redirect(request.user)

    # Fetch or safely create the recruiter's company profile
    company_profile, _ = CompanyProfile.objects.get_or_create(
        user=request.user,
        defaults={'company_name': f"{request.user.username}'s Company"}
    )

    # Query all jobs posted by this recruiter
    posted_jobs = Job.objects.filter(recruiter=request.user).order_by('-created_at')

    context = {
        'company_profile': company_profile,
        'posted_jobs': posted_jobs[:5],  # only latest 5 jobs on dashboard 
        'total_jobs': posted_jobs.count(),
        'active_jobs': posted_jobs.filter(is_active=True).count(),
        'closed_jobs': posted_jobs.filter(is_active=False).count(),
        'internships_count': posted_jobs.filter(job_type='internship').count(),
    }
    return render(request, 'accounts/recruiter_dashboard.html', context)

# Display job seeker workspace with real application tracker and latest openings
@login_required
def seeker_dashboard_view(request):
    if request.user.role != CustomUser.Role.SEEKER:
        messages.warning(request, 'This dashboard is only accessible to job seekers.')
        return get_role_redirect(request.user)

    candidate_profile, _ = CandidateProfile.objects.get_or_create(user=request.user)

    applications_qs = Application.objects.filter(
        applicant=request.user
    ).select_related(
        'job', 'job__recruiter', 'job__recruiter__company_profile'
    ).order_by('-applied_at')

    recommended_jobs = Job.objects.filter(is_active=True).select_related(
        'recruiter', 'recruiter__company_profile'
    ).order_by('-created_at')[:6]

    context = {
        'candidate_profile': candidate_profile,
        'applications': applications_qs[:10],
        'total_applied': applications_qs.count(),
        'shortlisted_count': applications_qs.filter(status='shortlisted').count(),
        'interview_count': applications_qs.filter(status='interview').count(),
        'hired_count': applications_qs.filter(status='hired').count(),
        'recommended_jobs': recommended_jobs,
    }
    return render(request, 'accounts/seeker_dashboard.html', context)

# All-in-one Job Seeker Profile, Experience, Education, and Password Settings view
@login_required
def seeker_profile_view(request):
    if request.user.role != CustomUser.Role.SEEKER:
        messages.warning(request, 'This profile page is only for job seekers.')
        return get_role_redirect(request.user)

    profile, _ = CandidateProfile.objects.get_or_create(user=request.user)

    name_form = UserNameForm(instance=request.user)
    profile_form = CandidateProfileForm(instance=profile)
    exp_form = ExperienceForm()
    edu_form = EducationForm()
    password_form = StyledPasswordChangeForm(request.user)
    active_tab = 'profile'

    if request.method == 'POST':
        form_type = request.POST.get('form_type')

        if form_type == 'profile':
            name_form = UserNameForm(request.POST, instance=request.user)
            profile_form = CandidateProfileForm(request.POST, request.FILES, instance=profile)
            if name_form.is_valid() and profile_form.is_valid():
                name_form.save()
                profile_form.save()
                messages.success(request, 'Your profile has been updated.')
                return redirect('seeker_profile')

        elif form_type == 'add_experience':
            active_tab = 'experience'
            exp_form = ExperienceForm(request.POST)
            if exp_form.is_valid():
                exp = exp_form.save(commit=False)
                exp.profile = profile
                exp.save()
                messages.success(request, 'Experience added to your profile.')
                return redirect('seeker_profile')

        elif form_type == 'add_education':
            active_tab = 'education'
            edu_form = EducationForm(request.POST)
            if edu_form.is_valid():
                edu = edu_form.save(commit=False)
                edu.profile = profile
                edu.save()
                messages.success(request, 'Education added to your profile.')
                return redirect('seeker_profile')

        elif form_type == 'password':
            active_tab = 'security'
            password_form = StyledPasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                # Keep the user logged in after changing password
                update_session_auth_hash(request, user)
                messages.success(request, 'Your password was updated successfully.')
                return redirect('seeker_profile')

    context = {
        'profile': profile,
        'name_form': name_form,
        'profile_form': profile_form,
        'exp_form': exp_form,
        'edu_form': edu_form,
        'password_form': password_form,
        'experiences': profile.experiences.all(),
        'educations': profile.educations.all(),
        'active_tab': active_tab,
        'all_skills': list(Skill.objects.order_by('name').values_list('name', flat=True)),
    }
    return render(request, 'accounts/seeker_profile.html', context)


# Delete a candidate experience entry safely via POST
@login_required
def delete_experience_view(request, pk):
    if request.method == 'POST' and request.user.role == CustomUser.Role.SEEKER:
        exp = get_object_or_404(Experience, pk=pk, profile__user=request.user)
        exp.delete()
        messages.info(request, 'Experience entry removed.')
    return redirect('seeker_profile')


# Delete a candidate education entry safely via POST
@login_required
def delete_education_view(request, pk):
    if request.method == 'POST' and request.user.role == CustomUser.Role.SEEKER:
        edu = get_object_or_404(Education, pk=pk, profile__user=request.user)
        edu.delete()
        messages.info(request, 'Education entry removed.')
    return redirect('seeker_profile')


# All-in-one Recruiter Company Profile & Password Settings view
@login_required
def recruiter_profile_view(request):
    if request.user.role != CustomUser.Role.RECRUITER:
        messages.warning(request, 'This profile page is only for recruiters.')
        return get_role_redirect(request.user)

    company_profile, _ = CompanyProfile.objects.get_or_create(
        user=request.user,
        defaults={'company_name': f"{request.user.username}'s Company"}
    )

    name_form = UserNameForm(instance=request.user)
    company_form = CompanyProfileForm(instance=company_profile)
    password_form = StyledPasswordChangeForm(request.user)
    active_tab = 'profile'

    if request.method == 'POST':
        form_type = request.POST.get('form_type')

        if form_type == 'profile':
            name_form = UserNameForm(request.POST, instance=request.user)
            company_form = CompanyProfileForm(request.POST, request.FILES, instance=company_profile)
            if name_form.is_valid() and company_form.is_valid():
                name_form.save()
                company_form.save()
                messages.success(request, 'Company profile updated successfully.')
                return redirect('recruiter_profile')

        elif form_type == 'password':
            active_tab = 'security'
            password_form = StyledPasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'Your password was updated successfully.')
                return redirect('recruiter_profile')

    context = {
        'company_profile': company_profile,
        'name_form': name_form,
        'company_form': company_form,
        'password_form': password_form,
        'active_jobs_count': Job.objects.filter(recruiter=request.user, is_active=True).count(),
        'active_tab': active_tab,
    }
    return render(request, 'accounts/recruiter_profile.html', context)

# Simple 3-step forgot password flow using a 6-digit email OTP stored in session
def forgot_password_view(request):
    User = get_user_model()
    session_key = 'reset_otp_data'

    # Allow user to go back and enter a different email address
    if request.GET.get('change_email') == '1':
        request.session.pop(session_key, None)
        return redirect('forgot_password')

    data = request.session.get(session_key)

    # Clear expired OTP data automatically (10-minute validity)
    if data and time.time() > data.get('expires_at', 0):
        request.session.pop(session_key, None)
        data = None
        if request.method == 'POST':
            messages.warning(request, 'OTP expired. Please enter your email again.')
            return redirect('forgot_password')

    # Determine current step from session state
    if data and data.get('verified'):
        step = 'new_password'
    elif data:
        step = 'otp'
    else:
        step = 'email'

    error = ''
    entered_email = ''

    if request.method == 'POST':
        action = request.POST.get('action', '')

        # Step 1: Check email and send a 6-digit OTP
        if action == 'send_otp':
            entered_email = request.POST.get('email', '').strip()
            if not entered_email:
                error = 'Please enter your email address.'
                step = 'email'
            else:
                user = User.objects.filter(email__iexact=entered_email, is_active=True).first()
                if not user:
                    error = 'This email is not registered.'
                    step = 'email'
                else:
                    otp = str(secrets.randbelow(900000) + 100000)
                    request.session[session_key] = {
                        'email': user.email,
                        'otp': otp,
                        'expires_at': time.time() + 600,
                        'verified': False,
                        'attempts': 0,
                    }

                    subject = 'Your NexRole Password Reset OTP'
                    body = (
                        f'Hi {user.get_full_name() or user.username},\n\n'
                        f'Your OTP to reset your NexRole password is: {otp}\n\n'
                        'This OTP will expire in 10 minutes. '
                        'If you did not request this, please ignore this email.'
                    )
                    # Send in a background thread so the page responds immediately
                    threading.Thread(
                        target=send_mail,
                        args=(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email]),
                        daemon=True,
                    ).start()

                    messages.success(request, f'A 6-digit OTP has been sent to {user.email}.')
                    return redirect('forgot_password')

        # Optional: Resend a fresh OTP to the same email
        elif action == 'resend_otp':
            if not data or data.get('verified'):
                return redirect('forgot_password')

            user = User.objects.filter(email__iexact=data['email'], is_active=True).first()
            if not user:
                request.session.pop(session_key, None)
                return redirect('forgot_password')

            otp = str(secrets.randbelow(900000) + 100000)
            data['otp'] = otp
            data['expires_at'] = time.time() + 600
            data['attempts'] = 0
            request.session[session_key] = data

            subject = 'Your New NexRole Password Reset OTP'
            body = (
                f'Hi {user.get_full_name() or user.username},\n\n'
                f'Your new OTP to reset your NexRole password is: {otp}\n\n'
                'This OTP will expire in 10 minutes.'
            )
            threading.Thread(
                target=send_mail,
                args=(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email]),
                daemon=True,
            ).start()

            messages.success(request, f'A new OTP has been sent to {user.email}.')
            return redirect('forgot_password')

        # Step 2: Verify the OTP entered by the user
        elif action == 'verify_otp':
            if not data:
                messages.warning(request, 'OTP expired. Please request a new one.')
                return redirect('forgot_password')

            entered_otp = request.POST.get('otp', '').strip()
            if hmac.compare_digest(entered_otp, str(data['otp'])):
                data['verified'] = True
                data['expires_at'] = time.time() + 600
                request.session[session_key] = data
                messages.success(request, 'OTP verified! Enter your new password below.')
                return redirect('forgot_password')

            data['attempts'] = data.get('attempts', 0) + 1
            if data['attempts'] >= 5:
                request.session.pop(session_key, None)
                messages.error(request, 'Too many wrong attempts. Please request a new OTP.')
                return redirect('forgot_password')

            request.session[session_key] = data
            remaining = 5 - data['attempts']
            error = f'Invalid OTP. {remaining} attempt(s) left.'
            step = 'otp'

        # Step 3: Save the new password after OTP verification
        elif action == 'change_password':
            if not data or not data.get('verified'):
                messages.warning(request, 'Please verify your OTP first.')
                return redirect('forgot_password')

            password1 = request.POST.get('new_password1', '')
            password2 = request.POST.get('new_password2', '')
            user = User.objects.filter(email__iexact=data['email'], is_active=True).first()

            if not user:
                request.session.pop(session_key, None)
                messages.error(request, 'Account not found. Please try again.')
                return redirect('forgot_password')

            if not password1 or not password2:
                error = 'Please fill in both password fields.'
                step = 'new_password'
            elif password1 != password2:
                error = 'Passwords do not match.'
                step = 'new_password'
            else:
                try:
                    validate_password(password1, user=user)
                except ValidationError as exc:
                    error = ' '.join(exc.messages)
                    step = 'new_password'
                else:
                    user.set_password(password1)
                    user.save(update_fields=['password'])
                    request.session.pop(session_key, None)
                    messages.success(request, 'Password changed successfully! Please log in.')
                    return redirect('login')

    return render(request, 'accounts/forgot_password.html', {
        'step': step,
        'error': error,
        'entered_email': entered_email,
        'reset_email': data.get('email', '') if data else '',
    })