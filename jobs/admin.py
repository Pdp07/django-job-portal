from django.contrib import admin
from .models import Category, Skill, Job, Application

@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ['title', 'recruiter', 'job_type', 'work_mode', 'is_active', 'created_at']
    list_filter = ['job_type', 'work_mode', 'is_active', 'category']
    search_fields = ['title', 'location', 'description']


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ['applicant', 'job', 'status', 'applied_at']
    list_filter = ['status', 'applied_at']
    search_fields = ['applicant__username', 'job__title']


admin.site.register(Category)
admin.site.register(Skill)