from django import forms
from .models import Team, Player

class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ['name', 'logo']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control bg-dark text-white', 'placeholder': 'Enter Team Name'}),
            'logo': forms.FileInput(attrs={'class': 'form-control bg-dark text-white'}),
        }

class PlayerForm(forms.ModelForm):
    class Meta:
        model = Player
        fields = ['name', 'role', 'image'] # Team is handled in view
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control bg-dark text-white', 'placeholder': 'Player Name'}),
            'role': forms.Select(attrs={'class': 'form-select bg-dark text-white'}),
            'image': forms.FileInput(attrs={'class': 'form-control bg-dark text-white'}),
        }
