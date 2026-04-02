from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Role, User, VendorProfile


class CustomerRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "password1", "password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = Role.CUSTOMER
        if commit:
            user.save()
        return user


class VendorRegisterForm(forms.ModelForm):
    username = forms.CharField(max_length=150)
    email = forms.EmailField()
    password1 = forms.CharField(widget=forms.PasswordInput)
    password2 = forms.CharField(widget=forms.PasswordInput)

    class Meta:
        model = VendorProfile
        fields = ("business_name", "tax_id")

    def clean_password2(self):
        p1 = self.cleaned_data.get("password1")
        p2 = self.cleaned_data.get("password2")
        if p1 != p2:
            raise forms.ValidationError("Passwords do not match.")
        return p2

    def save(self, commit=True):
        raise RuntimeError("Use save_vendor()")


def save_vendor(form: VendorRegisterForm) -> tuple[User, VendorProfile]:
    u = User.objects.create_user(
        username=form.cleaned_data["username"],
        email=form.cleaned_data["email"],
        password=form.cleaned_data["password1"],
        role=Role.VENDOR,
    )
    vp = VendorProfile.objects.create(
        user=u,
        business_name=form.cleaned_data["business_name"],
        tax_id=form.cleaned_data.get("tax_id") or "",
    )
    return u, vp
