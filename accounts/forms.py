from django import forms
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from .models import CandidateProfile, CompanyProfile, CustomUser, Education, Experience
from jobs.forms import resolve_skills_from_csv

# Form for registering a new user with role selection
class UserRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = CustomUser
        fields = ['username', 'email', 'role']

    # Apply Bootstrap styling and placeholders to form fields
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Firstname_Lastname',
        })
        self.fields['email'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'you@example.com',
        })
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Create a strong password',
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Confirm your password',
        })

    # Ensure each email address is registered only once
    def clean_email(self):
        email = self.cleaned_data.get('email').lower()
        if CustomUser.objects.filter(email=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

# Form for logging in with email and password
class UserLoginForm(forms.Form):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'you@example.com',
        })
    )
    password = forms.CharField(
        required=True,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your password',
        })
    )

# Form to update user's real full name (first & last name)
class UserNameForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First name'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last name'}),
        }


# Form for updating job seeker profile details, photo, skills, and resume
# Form for updating job seeker profile details, photo, skills, and resume
class CandidateProfileForm(forms.ModelForm):
    skills_input = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={'id': 'id_skills_input', 'data-skill-hidden': 'true'}),
    )

    class Meta:
        model = CandidateProfile
        fields = [
            'profile_pic', 'phone', 'location', 'bio', 'is_fresher',
            'resume', 'github_url', 'linkedin_url', 'portfolio_url',
        ]
        widgets = {
            'profile_pic': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+91 98765 43210'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Ahmedabad, Gujarat'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Write a short summary about your background and career goals...'}),
            'is_fresher': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'resume': forms.FileInput(attrs={'class': 'form-control', 'accept': '.pdf,.doc,.docx'}),
            'github_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://github.com/username'}),
            'linkedin_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://linkedin.com/in/username'}),
            'portfolio_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://yourportfolio.com'}),
        }

    # Pre-populate existing candidate skills in the hidden tag input
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            existing_skills = self.instance.skills.order_by('name').values_list('name', flat=True)
            self.fields['skills_input'].initial = ', '.join(existing_skills)

    # Sync resolved skills to CandidateProfile ManyToMany relation on save
    def save(self, commit=True):
        instance = super().save(commit=commit)
        raw_skills = self.cleaned_data.get('skills_input', '')

        def save_skills():
            instance.skills.set(resolve_skills_from_csv(raw_skills))

        if commit:
            save_skills()
        else:
            old_save_m2m = self.save_m2m

            def new_save_m2m():
                old_save_m2m()
                save_skills()

            self.save_m2m = new_save_m2m

        return instance

# Form to add work or internship experience
class ExperienceForm(forms.ModelForm):
    class Meta:
        model = Experience
        fields = ['role_title', 'company_name', 'work_type', 'start_date', 'end_date', 'is_current', 'description']
        widgets = {
            'role_title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Python Developer Intern'}),
            'company_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Tech Solutions Pvt Ltd'}),
            'work_type': forms.Select(attrs={'class': 'form-select'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'end_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'is_current': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Key responsibilities or achievements...'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        is_current = cleaned_data.get('is_current')

        if is_current:
            cleaned_data['end_date'] = None
        elif start_date and end_date and end_date < start_date:
            self.add_error('end_date', 'End date cannot be earlier than start date.')
        return cleaned_data


# Form to add education details
class EducationForm(forms.ModelForm):
    class Meta:
        model = Education
        fields = ['degree', 'institution', 'start_year', 'end_year', 'grade_or_cgpa']
        widgets = {
            'degree': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. B.Tech in Computer Science'}),
            'institution': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Gujarat Technological University'}),
            'start_year': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '2022'}),
            'end_year': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '2026 (optional)'}),
            'grade_or_cgpa': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 8.5 CGPA or 82%'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_year = cleaned_data.get('start_year')
        end_year = cleaned_data.get('end_year')
        if start_year and end_year and end_year < start_year:
            self.add_error('end_year', 'End year cannot be earlier than start year.')
        return cleaned_data


# Form for updating recruiter's company profile
class CompanyProfileForm(forms.ModelForm):
    class Meta:
        model = CompanyProfile
        fields = ['company_name', 'logo', 'industry', 'company_size', 'website', 'location', 'description']
        widgets = {
            'company_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Company name'}),
            'logo': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'industry': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. IT Services, FinTech, EdTech'}),
            'company_size': forms.Select(attrs={'class': 'form-select'}),
            'website': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://yourcompany.com'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Bengaluru, India'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Tell candidates about your company, culture, and mission...'}),
        }


# Bootstrap-styled password change form
class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Current password'})
        self.fields['new_password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'New password'})
        self.fields['new_password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirm new password'})