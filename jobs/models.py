from django.db import models
from django.conf import settings

class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def __str__(self):
        return self.name

class Skill(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

class Job(models.Model):
    JOB_TYPE_CHOICES = (
        ('full_time', 'Full-time'),
        ('part_time', 'Part-time'),
        ('internship', 'Internship'),
        ('contract', 'Contract'),
    )
    WORK_MODE_CHOICES = (
        ('remote', 'Remote'),
        ('hybrid', 'Hybrid'),
        ('on_site', 'On-site'),
    )
    EXPERIENCE_CHOICES = (
        ('fresher', 'Fresher'),
        ('0-1', '0-1 Years'),
        ('1-3', '1-3 Years'),
        ('3+', '3+ Years'),
    )
    PAY_PERIOD_CHOICES = (
        ('per_month', 'Per Month'),
        ('per_year', 'Per Year'),
        ('unpaid', 'Unpaid'),
    )

    recruiter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='posted_jobs'
    )
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='jobs'
    )
    skills_required = models.ManyToManyField(Skill, blank=True, related_name='jobs')

    title = models.CharField(max_length=200)
    job_type = models.CharField(max_length=20, choices=JOB_TYPE_CHOICES, default='full_time')
    work_mode = models.CharField(max_length=20, choices=WORK_MODE_CHOICES, default='on_site')
    location = models.CharField(max_length=150, blank=True)  # Remote ke liye blank chhod sakte hain
    experience_required = models.CharField(max_length=20, choices=EXPERIENCE_CHOICES, default='fresher')

    # For salary or stipend 
    min_pay = models.PositiveIntegerField(null=True, blank=True)
    max_pay = models.PositiveIntegerField(null=True, blank=True)
    pay_period = models.CharField(max_length=20, choices=PAY_PERIOD_CHOICES, default='per_month')

    # Only For Internship / Contract 
    duration_months = models.PositiveIntegerField(null=True, blank=True)
    has_ppo = models.BooleanField(default=False)

    openings = models.PositiveIntegerField(default=1)
    description = models.TextField()
    deadline = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.get_job_type_display()})"

class Application(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('shortlisted', 'Shortlisted'),
        ('interview', 'Interview'),
        ('hired', 'Hired'),
        ('rejected', 'Rejected'),
    )

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='applications')
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='applications'
    )
    resume = models.FileField(upload_to='resumes/applications/')
    cover_note = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    recruiter_note = models.TextField(blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-applied_at']
        constraints = [
            models.UniqueConstraint(
                fields=['job', 'applicant'], name='unique_job_application'
            )
        ]

    def __str__(self):
        return f"{self.applicant.username} -> {self.job.title} ({self.status})"