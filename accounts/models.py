from django.db import models
from django.contrib.auth.models import AbstractUser

class CustomUser(AbstractUser):
    class Role(models.IntegerChoices):
        SEEKER = 0, "Job Seeker"
        RECRUITER = 1, "Recruiter"

    role = models.PositiveSmallIntegerField(
        choices=Role.choices,
        default=Role.SEEKER
    )

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

class CandidateProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name="candidate_profile")
    profile_pic = models.ImageField(upload_to="profile_pics/", blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True)
    location = models.CharField(max_length=100, blank=True)
    bio = models.TextField(blank=True)
    is_fresher = models.BooleanField(default=True)
    skills = models.ManyToManyField('jobs.Skill', blank=True, related_name='candidates')
    resume = models.FileField(upload_to='resumes/default/', blank=True, null=True)
    github_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    portfolio_url = models.URLField(blank=True)
    saved_jobs = models.ManyToManyField('jobs.Job', blank=True, related_name='saved_by')

    def __str__(self):
        return f"Candidate: {self.user.username}"

class Experience(models.Model):
    WORK_TYPE_CHOICES = (
        ('internship', 'Internship'),
        ('full_time', 'Full-time'),
        ('part_time', 'Part-time'),
        ('freelance', 'Freelance'),
    )
    profile = models.ForeignKey(
        CandidateProfile, on_delete=models.CASCADE, related_name='experiences'
    )
    company_name = models.CharField(max_length=150)
    role_title = models.CharField(max_length=150)
    work_type = models.CharField(max_length=20, choices=WORK_TYPE_CHOICES, default='internship')
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return f"{self.role_title} at {self.company_name}"

class Education(models.Model):
    profile = models.ForeignKey(
        CandidateProfile, on_delete=models.CASCADE, related_name='educations'
    )
    degree = models.CharField(max_length=150)
    institution = models.CharField(max_length=200)
    start_year = models.PositiveIntegerField()
    end_year = models.PositiveIntegerField(null=True, blank=True)
    grade_or_cgpa = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ['-start_year']

    def __str__(self):
        return f"{self.degree} - {self.institution}"

class CompanyProfile(models.Model):
    COMPANY_SIZE_CHOICES = (
        ('1-10', '1-10 employees'),
        ('11-50', '11-50 employees'),
        ('51-200', '51-200 employees'),
        ('201-500', '201-500 employees'),
        ('500+', '500+ employees'),
    )
    user = models.OneToOneField(
        CustomUser, on_delete=models.CASCADE, related_name='company_profile'
    )
    company_name = models.CharField(max_length=200)
    logo = models.ImageField(upload_to='company_logos/', blank=True, null=True)
    industry = models.CharField(max_length=100, blank=True)
    company_size = models.CharField(max_length=20, choices=COMPANY_SIZE_CHOICES, blank=True)
    website = models.URLField(blank=True)
    location = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.company_name