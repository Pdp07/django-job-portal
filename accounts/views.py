from django.shortcuts import redirect, render
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.db.models import Count
from jobs.models import Category, Job
from .forms import UserLoginForm, UserRegisterForm
from .models import CandidateProfile, CompanyProfile, CustomUser


# Render the home page with live stats, categories, and latest jobs
def home_view(request):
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
        return redirect("home")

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
            messages.success(request, f'Welcome to JobPortal, {user.username}! Your account is ready.')
            return redirect("home")
    else:
        form = UserRegisterForm()
        
    return render(request, "accounts/register.html", {"form" : form})

# Handle user login using email and password
def login_view(request):
    # Redirect already logged-in users
    if request.user.is_authenticated:
        return redirect("home")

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
                if user.is_superuser or user.is_staff:
                    return redirect("admin:index")
                return redirect("home")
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