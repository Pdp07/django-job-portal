from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import CandidateProfile, CustomUser
from jobs.models import Application, Job
from .permissions import IsRecruiter, IsSeeker
from .serializers import (
    ApplicationSerializer,
    ApplicationStatusUpdateSerializer,
    ApplyJobSerializer,
    JobSerializer,
    LoginSerializer,
    SaveJobResponseSerializer,
)


# Authenticate active users via email or username and issue JWT token pair
class LoginAPIView(APIView):
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        identifier = serializer.validated_data['email'].strip()
        password = serializer.validated_data['password']

        user = CustomUser.objects.filter(
            Q(email__iexact=identifier) | Q(username__iexact=identifier),
            is_active=True,
        ).first()

        if not user or not user.check_password(password):
            return Response(
                {'detail': 'Invalid email or password.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refresh = RefreshToken.for_user(user)
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'username': user.username,
            'role': user.get_role_display(),
        })


# List all active job openings with optional keyword search (?q=)
class JobListAPIView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = JobSerializer

    def get_queryset(self):
        qs = Job.objects.filter(is_active=True).select_related(
            'recruiter', 'recruiter__company_profile'
        )
        q = self.request.query_params.get('q', '').strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(location__icontains=q))
        return qs


# Retrieve public details for a single active job opening
class JobDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    serializer_class = JobSerializer
    queryset = Job.objects.filter(is_active=True).select_related(
        'recruiter', 'recruiter__company_profile'
    )


# Toggle bookmark status on an active job for the authenticated job seeker
@extend_schema(request=None, responses=SaveJobResponseSerializer)
class ToggleSaveJobAPIView(APIView):
    permission_classes = [IsAuthenticated, IsSeeker]

    def post(self, request, pk):
        job = get_object_or_404(Job, pk=pk)
        profile, _ = CandidateProfile.objects.get_or_create(user=request.user)

        if profile.saved_jobs.filter(pk=job.pk).exists():
            profile.saved_jobs.remove(job)
            is_saved = False
            msg = 'Job removed from saved list.'
        else:
            if not job.is_active:
                return Response(
                    {'detail': 'Closed jobs cannot be saved.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            profile.saved_jobs.add(job)
            is_saved = True
            msg = 'Job saved successfully.'

        return Response({
            'saved': is_saved,
            'saved_count': profile.saved_jobs.count(),
            'message': msg,
        })


# Submit a job application using an uploaded resume or the saved profile resume
class ApplyJobAPIView(APIView):
    permission_classes = [IsAuthenticated, IsSeeker]
    parser_classes = [MultiPartParser, FormParser]
    serializer_class = ApplyJobSerializer

    def post(self, request, pk):
        job = get_object_or_404(Job, pk=pk)

        if not job.is_active:
            return Response(
                {'detail': 'This job opening is currently closed.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if job.deadline and job.deadline < timezone.localdate():
            return Response(
                {'detail': 'The application deadline for this job has passed.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if Application.objects.filter(job=job, applicant=request.user).exists():
            return Response(
                {'detail': 'You have already applied to this job.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ApplyJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        resume_file = serializer.validated_data.get('resume')
        use_profile_resume = serializer.validated_data.get('use_profile_resume', False)

        if not resume_file and use_profile_resume:
            profile = CandidateProfile.objects.filter(user=request.user).first()
            if not profile or not profile.resume:
                return Response(
                    {'detail': 'No default resume found in your profile. Please upload a file.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            resume_file = profile.resume

        application = Application.objects.create(
            job=job,
            applicant=request.user,
            resume=resume_file,
            cover_note=serializer.validated_data.get('cover_note', ''),
        )

        output = ApplicationSerializer(application, context={'request': request})
        return Response(output.data, status=status.HTTP_201_CREATED)


# List the authenticated job seeker's submitted applications with optional ?status= filter
class MyApplicationsListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsSeeker]
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        qs = Application.objects.filter(applicant=self.request.user).select_related(
            'job', 'job__recruiter', 'job__recruiter__company_profile'
        )
        status_filter = self.request.query_params.get('status', '').strip()
        valid_statuses = {choice[0] for choice in Application.STATUS_CHOICES}
        if status_filter in valid_statuses:
            qs = qs.filter(status=status_filter)
        return qs


# List the authenticated recruiter's posted jobs or create a new job opening
class RecruiterJobListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsRecruiter]
    serializer_class = JobSerializer

    def get_queryset(self):
        return Job.objects.filter(recruiter=self.request.user).select_related(
            'recruiter', 'recruiter__company_profile'
        )

    def perform_create(self, serializer):
        serializer.save(recruiter=self.request.user)


# Retrieve or update a single job opening owned by the authenticated recruiter
class RecruiterJobDetailAPIView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsRecruiter]
    serializer_class = JobSerializer

    def get_queryset(self):
        # Scope queryset to the logged-in recruiter so other recruiters' jobs return 404
        return Job.objects.filter(recruiter=self.request.user).select_related(
            'recruiter', 'recruiter__company_profile'
        )


# List applicants for the authenticated recruiter's jobs with optional ?job= and ?status= filters
class RecruiterApplicantsListAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsRecruiter]
    serializer_class = ApplicationSerializer

    def get_queryset(self):
        qs = Application.objects.filter(
            job__recruiter=self.request.user
        ).select_related(
            'job', 'job__recruiter', 'job__recruiter__company_profile', 'applicant'
        )

        job_id = self.request.query_params.get('job', '').strip()
        status_filter = self.request.query_params.get('status', '').strip()

        if job_id.isdigit():
            qs = qs.filter(job_id=int(job_id))

        valid_statuses = {choice[0] for choice in Application.STATUS_CHOICES}
        if status_filter in valid_statuses:
            qs = qs.filter(status=status_filter)

        return qs


# Update an applicant's hiring status and recruiter note for a recruiter-owned job
class ApplicationStatusUpdateAPIView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, IsRecruiter]
    serializer_class = ApplicationStatusUpdateSerializer
    http_method_names = ['patch', 'options', 'head']

    def get_queryset(self):
        # Scope queryset to the logged-in recruiter so other recruiters' applications return 404
        return Application.objects.filter(job__recruiter=self.request.user)