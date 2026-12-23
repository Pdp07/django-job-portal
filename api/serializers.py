from rest_framework import serializers
from jobs.models import Job, Application
import os


# Accept email username/password for login
class LoginSerializer(serializers.Serializer):
    email = serializers.CharField()
    password = serializers.CharField(write_only=True)


# convert Job model into clean JSON 
class JobSerializer(serializers.ModelSerializer):
    company_name = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = [
            'id',
            'title',
            'company_name',
            'job_type',
            'work_mode',
            'location',
            'experience_required',
            'min_pay',
            'max_pay',
            'pay_period',
            'openings',
            'description',
            'deadline',
            'is_active',
            'created_at',
        ]

    def get_company_name(self, obj) -> str:
        company = getattr(obj.recruiter, 'company_profile', None)
        return company.company_name if company and company.company_name else obj.recruiter.username

    def validate(self, attrs):
        min_pay = attrs.get('min_pay', self.instance.min_pay if self.instance else None)
        max_pay = attrs.get('max_pay', self.instance.max_pay if self.instance else None)
        if min_pay is not None and max_pay is not None and min_pay > max_pay:
            raise serializers.ValidationError({'max_pay': 'max_pay must be greater than or equal to min_pay.'})
        return attrs

# Validate resume upload or profile resume reuse when applying to a job
class ApplyJobSerializer(serializers.Serializer):
    resume = serializers.FileField(required=False, allow_null=True)
    use_profile_resume = serializers.BooleanField(required=False, default=False)
    cover_note = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_resume(self, file):
        if not file:
            return file
        ext = os.path.splitext(file.name)[1].lower()
        if ext not in {'.pdf', '.doc', '.docx'}:
            raise serializers.ValidationError('Only PDF, DOC, and DOCX files are allowed.')
        if file.size > 5 * 1024 * 1024:
            raise serializers.ValidationError('Resume file size must not exceed 5 MB.')
        return file

    def validate(self, attrs):
        if not attrs.get('resume') and not attrs.get('use_profile_resume'):
            raise serializers.ValidationError(
                'Upload a resume file or set use_profile_resume to true.'
            )
        return attrs


# Convert Application model instances to JSON for My Applications and apply response
class ApplicationSerializer(serializers.ModelSerializer):
    job_id = serializers.IntegerField(source='job.id', read_only=True)
    job_title = serializers.CharField(source='job.title', read_only=True)
    company_name = serializers.SerializerMethodField()
    applicant_name = serializers.SerializerMethodField()
    applicant_email = serializers.EmailField(source='applicant.email', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    resume_url = serializers.SerializerMethodField()

    class Meta:
        model = Application
        fields = [
            'id',
            'job_id',
            'job_title',
            'company_name',
            'applicant_name',
            'applicant_email',
            'status',
            'status_display',
            'cover_note',
            'recruiter_note',
            'resume_url',
            'applied_at',
        ]

    def get_company_name(self, obj) -> str:
        company = getattr(obj.job.recruiter, 'company_profile', None)
        return company.company_name if company and company.company_name else obj.job.recruiter.username

    def get_applicant_name(self, obj) -> str:
        return obj.applicant.get_full_name() or obj.applicant.username

    def get_resume_url(self, obj) -> str | None:
        if not obj.resume:
            return None
        request = self.context.get('request')
        return request.build_absolute_uri(obj.resume.url) if request else obj.resume.url

# Validate status and recruiter note updates from the Recruiter ATS API
class ApplicationStatusUpdateSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Application
        fields = ['id', 'status', 'status_display', 'recruiter_note', 'updated_at']
        read_only_fields = ['id', 'status_display', 'updated_at']

class SaveJobResponseSerializer(serializers.Serializer):
    saved = serializers.BooleanField()
    saved_count = serializers.IntegerField()
    message = serializers.CharField()