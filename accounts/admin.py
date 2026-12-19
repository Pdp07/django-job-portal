from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, CandidateProfile, Experience, Education, CompanyProfile


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    model = CustomUser
    list_display = ['username', 'email', 'role', 'is_active', 'is_staff']
    list_filter = ['role', 'is_active', 'is_staff']
    search_fields = ['username', 'email']
    fieldsets = UserAdmin.fieldsets + (
        ('Role Info', {'fields': ('role',)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Role Info', {'fields': ('role',)}),
    )


class ExperienceInline(admin.TabularInline):
    model = Experience
    extra = 1


class EducationInline(admin.TabularInline):
    model = Education
    extra = 1


@admin.register(CandidateProfile)
class CandidateProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'phone', 'location', 'is_fresher']
    list_filter = ['is_fresher', 'location']
    search_fields = ['user__username', 'user__email', 'location']
    filter_horizontal = ['skills']  # for selecting skill
    inlines = [ExperienceInline, EducationInline]


@admin.register(CompanyProfile)
class CompanyProfileAdmin(admin.ModelAdmin):
    list_display = ['company_name', 'user', 'industry', 'company_size', 'location']
    list_filter = ['industry', 'company_size']
    search_fields = ['company_name', 'user__username', 'location']


@admin.register(Experience)
class ExperienceAdmin(admin.ModelAdmin):
    list_display = ['role_title', 'company_name', 'work_type', 'profile', 'is_current']
    list_filter = ['work_type', 'is_current']
    search_fields = ['role_title', 'company_name', 'profile__user__username']


@admin.register(Education)
class EducationAdmin(admin.ModelAdmin):
    list_display = ['degree', 'institution', 'start_year', 'end_year', 'profile']
    search_fields = ['degree', 'institution', 'profile__user__username']