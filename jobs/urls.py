from django.urls import path
from . import views

urlpatterns = [
    # Public & Job Seeker routes
    path('', views.browse_jobs_view, name='browse_jobs'),
    path('my-applications/', views.my_applications_view, name='my_applications'),
    path('saved/', views.saved_jobs_view, name='saved_jobs'),
    path('<int:pk>/', views.job_detail_view, name='job_detail'),
    path('<int:pk>/save/', views.toggle_save_job_view, name='toggle_save_job'),
    # Recruiter job management routes
    path('my-jobs/', views.my_jobs_view, name='my_jobs'),
    path('post/', views.post_job_view, name='post_job'),
    path('<int:pk>/edit/', views.edit_job_view, name='edit_job'),
    path('<int:pk>/toggle-status/', views.toggle_job_status_view, name='toggle_job_status'),
    path('<int:pk>/delete/', views.delete_job_view, name='delete_job'),
    # Recruiter applicant tracking routes
    path('applicants/', views.recruiter_applicants_view, name='recruiter_applicants'),
    path('applicants/bulk-update/', views.bulk_update_applications_view, name='bulk_update_applications'),
    path('applicants/<int:pk>/', views.application_detail_view, name='application_detail'),
]