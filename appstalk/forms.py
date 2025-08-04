from django import forms

class IntegrationLabsConfigForm(forms.Form):
    api_key = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your Integration Labs API Key'
        }),
        label='API Key'
    )

class InviteLinkForm(forms.Form):
    client_name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Client Name'})
    )
    client_email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Client Email'})
    )
