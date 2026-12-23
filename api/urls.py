from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from . import views

urlpatterns = [
    # Swagger documentation
    path('schema/', SpectacularAPIView.as_view(), name='api_schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='api_schema'), name='api_docs'),

    # Auth & Public Jobs
    path('login/', views.LoginAPIView.as_view(), name='api_login'),
    path('jobs/', views.JobListAPIView.as_view(), name='api_jobs'),
    path('jobs/<int:pk>/', views.JobDetailAPIView.as_view(), name='api_job_detail'),

    # Protected Seeker Endpoints
    path('jobs/<int:pk>/save/', views.ToggleSaveJobAPIView.as_view(), name='api_save_job'),
    path('jobs/<int:pk>/apply/', views.ApplyJobAPIView.as_view(), name='api_apply_job'),
    path('my-applications/', views.MyApplicationsListAPIView.as_view(), name='api_my_applications'),

    # Protected Recruiter Endpoints
    path('recruiter/jobs/', views.RecruiterJobListCreateAPIView.as_view(), name='api_recruiter_jobs'),
    path('recruiter/jobs/<int:pk>/', views.RecruiterJobDetailAPIView.as_view(), name='api_recruiter_job_detail'),
    path('recruiter/applicants/', views.RecruiterApplicantsListAPIView.as_view(), name='api_recruiter_applicants'),
    path('recruiter/applicants/<int:pk>/status/', views.ApplicationStatusUpdateAPIView.as_view(), name='api_update_application_status'),
]