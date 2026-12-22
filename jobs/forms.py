from django import forms
from django.db import IntegrityError
from .models import Job, Application, Skill
import os

# Parse comma-separated skills, reuse existing skills case-insensitively, or create new ones
def resolve_skills_from_csv(raw_skills):
    if not raw_skills:
        return []

    max_len = Skill._meta.get_field('name').max_length or 50
    resolved = []
    seen = set()

    for item in raw_skills.split(','):
        clean_name = ' '.join(item.strip().split())
        if not clean_name:
            continue

        clean_name = clean_name[:max_len]
        key = clean_name.lower()
        if key in seen:
            continue
        seen.add(key)

        skill = Skill.objects.filter(name__iexact=clean_name).first()
        if not skill:
            try:
                skill = Skill.objects.create(name=clean_name)
            except IntegrityError:
                skill = Skill.objects.filter(name__iexact=clean_name).first()

        if skill:
            resolved.append(skill)

    return resolved

# Reusable form for creating and editing jobs or internships
class JobForm(forms.ModelForm):
    skills_input = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'id_skills_input', 'data-skill-hidden': 'true'}),
    )

    class Meta:
        model = Job
        fields = [
            'title', 'category', 'job_type', 'work_mode', 'location',
            'experience_required', 'openings', 'pay_period', 'min_pay',
            'max_pay', 'duration_months', 'has_ppo', 'deadline',
            'description',
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Junior Python / Django Developer',
            }),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'job_type': forms.Select(attrs={'class': 'form-select', 'id': 'id_job_type'}),
            'work_mode': forms.Select(attrs={'class': 'form-select'}),
            'location': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Ahmedabad, Gujarat (leave blank if Remote)',
            }),
            'experience_required': forms.Select(attrs={'class': 'form-select'}),
            'openings': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'pay_period': forms.Select(attrs={'class': 'form-select', 'id': 'id_pay_period'}),
            'min_pay': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 15000'}),
            'max_pay': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 25000'}),
            'duration_months': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'placeholder': 'e.g. 6'}),
            'has_ppo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'deadline': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 6,
                'placeholder': 'Describe role responsibilities, requirements, and perks...',
            }),
        }

    # Pre-populate existing job skills when editing a listing
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            existing_skills = self.instance.skills_required.order_by('name').values_list('name', flat=True)
            self.fields['skills_input'].initial = ', '.join(existing_skills)

    # Cross-field validation for pay range, work mode, and internship fields
    def clean(self):
        cleaned_data = super().clean()
        work_mode = cleaned_data.get('work_mode')
        location = (cleaned_data.get('location') or '').strip()
        pay_period = cleaned_data.get('pay_period')
        min_pay = cleaned_data.get('min_pay')
        max_pay = cleaned_data.get('max_pay')
        job_type = cleaned_data.get('job_type')
        openings = cleaned_data.get('openings')

        # Require city/location for hybrid and on-site openings
        if work_mode != 'remote' and not location:
            self.add_error('location', 'Please enter a location for Hybrid or On-site roles.')

        # Clear pay amounts if role is marked Unpaid
        if pay_period == 'unpaid':
            cleaned_data['min_pay'] = None
            cleaned_data['max_pay'] = None
        elif min_pay is not None and max_pay is not None and max_pay < min_pay:
            self.add_error('max_pay', 'Maximum pay cannot be less than minimum pay.')

        # Keep internship/contract fields clean for full-time or part-time roles
        if job_type not in ('internship', 'contract'):
            cleaned_data['duration_months'] = None
            cleaned_data['has_ppo'] = False

        if openings is not None and openings < 1:
            self.add_error('openings', 'There must be at least 1 opening.')

        return cleaned_data

    # Sync resolved skills to ManyToMany relation for both commit=True and commit=False
    def save(self, commit=True):
        instance = super().save(commit=commit)
        raw_skills = self.cleaned_data.get('skills_input', '')

        def save_skills():
            instance.skills_required.set(resolve_skills_from_csv(raw_skills))

        if commit:
            save_skills()
        else:
            old_save_m2m = self.save_m2m

            def new_save_m2m():
                old_save_m2m()
                save_skills()

            self.save_m2m = new_save_m2m

        return instance
        
# Form for candidates applying to a job with either saved or newly uploaded resume
class ApplicationForm(forms.ModelForm):
    use_profile_resume = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={
            'class': 'form-check-input',
            'id': 'id_use_profile_resume',
        }),
    )

    class Meta:
        model = Application
        fields = ['resume', 'cover_note']
        widgets = {
            'resume': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.doc,.docx',
                'id': 'id_application_resume',
            }),
            'cover_note': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Briefly explain why you are a good fit for this role (optional)...',
            }),
        }

    def __init__(self, *args, has_profile_resume=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.has_profile_resume = has_profile_resume
        # Validation handled in clean() so profile resume reuse works cleanly
        self.fields['resume'].required = False
        if has_profile_resume and not self.is_bound:
            self.fields['use_profile_resume'].initial = True

    def clean(self):
        cleaned_data = super().clean()
        resume = cleaned_data.get('resume')
        use_profile_resume = cleaned_data.get('use_profile_resume')

        if not resume and not (use_profile_resume and self.has_profile_resume):
            self.add_error('resume', 'Please upload your resume (PDF, DOC, or DOCX) to apply.')

        if resume:
            ext = os.path.splitext(resume.name)[1].lower()
            if ext not in ('.pdf', '.doc', '.docx'):
                self.add_error('resume', 'Only PDF, DOC, and DOCX files are allowed.')
            elif resume.size > 5 * 1024 * 1024:
                self.add_error('resume', 'Resume file size must be 5 MB or less.')

        return cleaned_data