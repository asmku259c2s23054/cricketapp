import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hari_cricket.settings')
django.setup()

from cricket.models import Team, Player

def seed():
    # Clear existing
    Team.objects.all().delete()
    Player.objects.all().delete()
    print("Cleared existing data.")

    # Create Teams
    csk = Team.objects.create(name="Chennai Super Kings", logo="")
    mi = Team.objects.create(name="Mumbai Indians", logo="")
    rcb = Team.objects.create(name="Royal Challengers Bangalore", logo="")
    
    print("Created Teams: CSK, MI, RCB")

    # Add Players CSK
    csk_players = [
        ("MS Dhoni", "Batsman"), ("Ravindra Jadeja", "All-rounder"), ("Ruturaj Gaikwad", "Batsman"),
        ("Deepak Chahar", "Bowler"), ("Moeen Ali", "All-rounder")
    ]
    for name, role in csk_players:
        Player.objects.create(name=name, team=csk, role=role)

    # Add Players MI
    mi_players = [
        ("Rohit Sharma", "Batsman"), ("Jasprit Bumrah", "Bowler"), ("Suryakumar Yadav", "Batsman"),
        ("Hardik Pandya", "All-rounder"), ("Ishan Kishan", "Batsman")
    ]
    for name, role in mi_players:
        Player.objects.create(name=name, team=mi, role=role)

    print("Added players to CSK and MI.")
    print("Seeding Complete!")

if __name__ == '__main__':
    seed()
