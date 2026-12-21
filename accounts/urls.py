from django.urls import path
from . import views

urlpatterns = [
    # Home page route
    path("", views.home_view, name="home"),
    # Authentication routes
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    # Dashboard routes
    path('recruiter/dashboard/', views.recruiter_dashboard_view, name='recruiter_dashboard'),
    path('seeker/dashboard/', views.seeker_dashboard_view, name='seeker_dashboard'),
    # Profile & settings routes
    path('seeker/profile/', views.seeker_profile_view, name='seeker_profile'),
    path('seeker/experience/<int:pk>/delete/', views.delete_experience_view, name='delete_experience'),
    path('seeker/education/<int:pk>/delete/', views.delete_education_view, name='delete_education'),
    path('recruiter/profile/', views.recruiter_profile_view, name='recruiter_profile'),
    # Forgot password 
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
]