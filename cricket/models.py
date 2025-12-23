from django.db import models
import re
from django.contrib.auth.models import User
# Ensure regex module is available for YouTube URL parsing

class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    profile_picture = models.ImageField(upload_to='profile_pics/', default='profile_pics/default.png', blank=True, null=True)
    caption = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return f"{self.user.username}'s Profile"


class Team(models.Model):
    name = models.CharField(max_length=100)
    logo = models.ImageField(upload_to='team_logos/')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class Player(models.Model):
    ROLE_CHOICES = [
        ('Batsman', 'Batsman'),
        ('Bowler', 'Bowler'),
        ('All-rounder', 'All-rounder'),
    ]
    name = models.CharField(max_length=100)
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='players')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    image = models.ImageField(upload_to='player_images/')
    
    # Stats (simple accumulation)
    total_runs = models.IntegerField(default=0)
    total_wickets = models.IntegerField(default=0)
    matches_played = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.name} ({self.team.name})"

class Match(models.Model):
    STATUS_CHOICES = [
        ('Upcoming', 'Upcoming'),
        ('Live', 'Live'),
        ('Completed', 'Completed'),
    ]
    name = models.CharField(max_length=200, default="Match")
    live_stream_link = models.URLField(blank=True, null=True, help_text="Enter YouTube encoded URL or stream link")
    team_a = models.ForeignKey(Team, related_name='matches_as_team_a', on_delete=models.CASCADE)

    team_b = models.ForeignKey(Team, related_name='matches_as_team_b', on_delete=models.CASCADE)
    overs = models.IntegerField(choices=[(2, '2'), (5, '5'), (10, '10'), (15, '15'), (20, '20')])
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Upcoming')
    winner = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name='won_matches')
    
    # Toss (optional feature, can implement later, for now fix batting team)
    batting_team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True, related_name='batting_matches')
    
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def youtube_embed_url(self):
        if not self.live_stream_link:
            return None
        
        # Robust Regex to extract video ID from virtually all YouTube formats
        # Matches ID after: watch?v=, embed/, v/, shorts/, live/ or youtu.be/
        # Captures 11 chars that are typical for YouTube IDs (alphanumeric, -, _)
        regex = r'(?:youtu\.be\/|youtube\.com\/(?:embed\/|v\/|watch\?v=|watch\?.+&v=|shorts\/|live\/))([\w-]{11})'
        
        match = re.search(regex, self.live_stream_link)
        
        if match:
            video_id = match.group(1)
            return f"https://www.youtube.com/embed/{video_id}"
        
        return self.live_stream_link # Fallback

    def __str__(self):
        return f"{self.team_a} vs {self.team_b} - {self.name}"

class Scorecard(models.Model):
    match = models.OneToOneField(Match, on_delete=models.CASCADE, related_name='scorecard')
    team_a_runs = models.IntegerField(default=0)
    team_a_wickets = models.IntegerField(default=0)
    team_a_overs = models.CharField(max_length=10, default="0.0") # stored as text for display convenience or float
    
    team_b_runs = models.IntegerField(default=0)
    team_b_wickets = models.IntegerField(default=0)
    team_b_overs = models.CharField(max_length=10, default="0.0")

    # Live State
    current_striker = models.ForeignKey(Player, related_name='on_strike', on_delete=models.SET_NULL, null=True, blank=True)
    current_non_striker = models.ForeignKey(Player, related_name='non_strike', on_delete=models.SET_NULL, null=True, blank=True)
    current_bowler = models.ForeignKey(Player, related_name='current_bowling', on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"Scorecard: {self.match}"

class Over(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name='innings_overs')
    inning = models.IntegerField(default=1) # 1 or 2
    over_number = models.IntegerField() # 1, 2, ... limit
    bowler = models.ForeignKey(Player, on_delete=models.SET_NULL, null=True)
    completed = models.BooleanField(default=False)

    def __str__(self):
        return f"Match {self.match.id} - Inning {self.inning} - Over {self.over_number}"

class Ball(models.Model):
    over = models.ForeignKey(Over, on_delete=models.CASCADE, related_name='balls')
    batsman = models.ForeignKey(Player, on_delete=models.SET_NULL, null=True, related_name='balls_faced')
    bowler = models.ForeignKey(Player, on_delete=models.SET_NULL, null=True, related_name='balls_bowled')
    runs = models.IntegerField(default=0)
    is_wide = models.BooleanField(default=False)
    is_no_ball = models.BooleanField(default=False)
    is_wicket = models.BooleanField(default=False)
    wicket_type = models.CharField(max_length=50, blank=True, null=True) # Bowled, Catch, etc.
    
    timestamp = models.DateTimeField(auto_now_add=True)
