from django import forms
from .models import Job


# Reusable form for creating and editing jobs or internships
class JobForm(forms.ModelForm):
    class Meta:
        model = Job
        fields = [
            'title', 'category', 'job_type', 'work_mode', 'location',
            'experience_required', 'openings', 'pay_period', 'min_pay',
            'max_pay', 'duration_months', 'has_ppo', 'deadline',
            'skills_required', 'description',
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
            'skills_required': forms.CheckboxSelectMultiple(),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 6,
                'placeholder': 'Describe role responsibilities, requirements, and perks...',
            }),
        }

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