from django.urls import path
from . import views

urlpatterns = [
    # Recruiter job management routes
    path('my-jobs/', views.my_jobs_view, name='my_jobs'),
    path('post/', views.post_job_view, name='post_job'),
    path('<int:pk>/edit/', views.edit_job_view, name='edit_job'),
    path('<int:pk>/toggle-status/', views.toggle_job_status_view, name='toggle_job_status'),
    path('<int:pk>/delete/', views.delete_job_view, name='delete_job'),
]