from django import forms
from django.contrib.auth.models import User
from .models import Match, Team, Player, UserProfile


class MatchForm(forms.ModelForm):
    class Meta:
        model = Match
        fields = ['name', 'team_a', 'team_b', 'overs', 'live_stream_link']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Final Match'}),
            'live_stream_link': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://www.youtube.com/embed/...'}),

            'team_a': forms.Select(attrs={'class': 'form-select'}),
            'team_b': forms.Select(attrs={'class': 'form-select'}),
            'overs': forms.Select(attrs={'class': 'form-select'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        team_a = cleaned_data.get("team_a")
        team_b = cleaned_data.get("team_b")

        if team_a and team_b and team_a == team_b:
            raise forms.ValidationError("Team A and Team B cannot be the same.")

    def clean_live_stream_link(self):
        url = self.cleaned_data.get('live_stream_link')
        if not url:
            return url
        
        try:
            # Clean strict youtube URLs
            video_id = None
            if 'youtube.com/watch' in url and 'v=' in url:
                video_id = url.split('v=')[1].split('&')[0]
            elif 'youtu.be/' in url:
                video_id = url.split('youtu.be/')[1].split('?')[0]
            elif 'youtube.com/shorts/' in url:
                video_id = url.split('shorts/')[1].split('?')[0]
            elif 'youtube.com/embed/' in url:
                video_id = url.split('embed/')[1].split('?')[0]
            
            if video_id:
                return f"https://www.youtube.com/embed/{video_id}"
            
        except Exception:
             # Just return original if we can't parse, though it might fail
             pass
        
        return url


class UserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }

class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['profile_picture', 'caption']
        widgets = {
            'profile_picture': forms.FileInput(attrs={'class': 'form-control'}),
            'caption': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

