from django.shortcuts import render, redirect, get_object_or_404
from .models import Match, Player, Team, Scorecard, Over, Ball, UserProfile
from django.db.models import Sum, Count, Max, Q
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login as auth_login
from .forms import MatchForm, UserUpdateForm, ProfileUpdateForm
from .forms_team_player import TeamForm, PlayerForm
from django.contrib import messages

def dashboard(request):
    live_matches = Match.objects.filter(status='Live').order_by('-created_at')
    completed_matches = Match.objects.filter(status='Completed').order_by('-created_at')[:5]
    # Show newest created matches first so the user sees what they just created
    upcoming_matches = Match.objects.filter(status='Upcoming').order_by('-created_at')[:5]
    
    top_run_scorer = Player.objects.annotate(
        calc_runs=Sum('balls_faced__runs', filter=Q(balls_faced__is_wide=False))
    ).order_by('-calc_runs').first()

    if top_run_scorer:
        if top_run_scorer.calc_runs is None or top_run_scorer.calc_runs == 0:
             top_run_scorer = None
        else:
             top_run_scorer.total_runs = top_run_scorer.calc_runs

    top_wicket_taker = Player.objects.annotate(
        calc_wickets=Count('balls_bowled', filter=Q(balls_bowled__is_wicket=True) & ~Q(balls_bowled__wicket_type='Run Out'))
    ).order_by('-calc_wickets').first()

    if top_wicket_taker:
        if top_wicket_taker.calc_wickets is None or top_wicket_taker.calc_wickets == 0:
            top_wicket_taker = None
        else:
            top_wicket_taker.total_wickets = top_wicket_taker.calc_wickets

    context = {
        'live_matches': live_matches,
        'completed_matches': completed_matches,
        'upcoming_matches': upcoming_matches,
        'top_run_scorer': top_run_scorer,
        'top_wicket_taker': top_wicket_taker,
    }
    return render(request, 'dashboard.html', context)

@login_required
def create_match(request):
    if request.method == 'POST':
        form = MatchForm(request.POST)
        if form.is_valid():
            match = form.save()
            # Initialize Scorecard (and set initial batting/bowling teams)
            Scorecard.objects.create(match=match)
            # Default Batting A, Bowling B
            match.batting_team = match.team_a
            match.save()
            messages.success(request, "Match created successfully!")
            return redirect('dashboard')
        else:
             messages.error(request, "Error creating match. Please check the form below.")
    else:
        form = MatchForm()
    return render(request, 'create_match.html', {'form': form})

@login_required
def edit_match(request, match_id):
    match = get_object_or_404(Match, pk=match_id)
    if request.method == 'POST':
        form = MatchForm(request.POST, instance=match)
        if form.is_valid():
            form.save()
            messages.success(request, "Match updated successfully!")
            return redirect('dashboard')
    else:
        form = MatchForm(instance=match)
    return render(request, 'edit_match.html', {'form': form, 'match': match})

@login_required
def delete_match(request, match_id):
    match = get_object_or_404(Match, pk=match_id)
    match.delete()
    messages.success(request, "Match deleted successfully.")
    return redirect('dashboard')


@login_required
def match_detail(request, match_id):
    match = get_object_or_404(Match, pk=match_id)
    scorecard = match.scorecard
    
    # Determine Teams
    batting_team = match.batting_team
    bowling_team = match.team_b if batting_team == match.team_a else match.team_a
    
    # Determine current inning number
    current_inning_num = 1 if batting_team == match.team_a else 2

    # Get Current Over (Must belong to current inning)
    current_over = Over.objects.filter(match=match, inning=current_inning_num, completed=False).last()

    # --- ACTION HANDLERS ---
    if request.method == 'POST':
        action = request.POST.get('action')

        # 1. Start Match / Update Status
        if action == 'start_match':
            match.status = 'Live'
            match.save()
            return redirect('match_detail', match_id=match.id)

        # 2. Select Batsmen
        if action == 'select_batsmen':
            striker_id = request.POST.get('striker')
            non_striker_id = request.POST.get('non_striker')
            if striker_id and non_striker_id:
                if striker_id == non_striker_id:
                     messages.error(request, "Striker and Non-Striker cannot be the same player!")
                else:
                    scorecard.current_striker = get_object_or_404(Player, pk=striker_id)
                    scorecard.current_non_striker = get_object_or_404(Player, pk=non_striker_id)
                    scorecard.save()

        # 3. Select Bowler (Start Over)
        if action == 'select_bowler':
            bowler_id = request.POST.get('bowler')
            if bowler_id:
                bowler = get_object_or_404(Player, pk=bowler_id)
                scorecard.current_bowler = bowler
                
                # Calculate over number and inning
                current_inning_num = 1 if match.batting_team == match.team_a else 2
                
                prev_over_count = Over.objects.filter(match=match, inning=current_inning_num).count()
                Over.objects.create(
                    match=match,
                    bowler=bowler,
                    over_number=prev_over_count + 1,
                    inning=current_inning_num
                )
                scorecard.save()

        # 4. Record Ball
        if action == 'record_ball' and current_over:
            runs = int(request.POST.get('runs', 0))
            ball_type = request.POST.get('ball_type', 'normal') # normal, wide, no_ball
            is_wicket = 'is_wicket' in request.POST
            wicket_type = request.POST.get('wicket_type')
            
            is_wide = (ball_type == 'wide')
            is_no_ball = (ball_type == 'no_ball')
            
            # Save Ball
            ball = Ball.objects.create(
                over=current_over,
                batsman=scorecard.current_striker,
                bowler=current_over.bowler,
                runs=runs,
                is_wide=is_wide,
                is_no_ball=is_no_ball,
                is_wicket=is_wicket,
                wicket_type=wicket_type
            )
            
            # --- UPDATE SCORECARD ---
            extra_runs = 0
            if is_wide or is_no_ball:
                extra_runs = 1
            
            total_ball_runs = runs + extra_runs
            
            # Update Runs/Wickets
            if batting_team == match.team_a:
                scorecard.team_a_runs += total_ball_runs
                if is_wicket:
                    scorecard.team_a_wickets += 1
            else:
                scorecard.team_b_runs += total_ball_runs
                if is_wicket:
                    scorecard.team_b_wickets += 1
            
                # Update Player Stats (Batsman) - Accumulate total runs (Simplified)
                # Note: We update career stats here. Match stats will be calculated on the fly in view.
                if not is_wide: 
                    scorecard.current_striker.total_runs += runs
                    scorecard.current_striker.save()
                    
                    if runs >= 4 or runs >= 6:
                        pass # Could track boundaries later
            
                if is_wicket:
                    scorecard.current_striker = None # Striker is out, need new selections
                    messages.warning(request, "WICKET! Select new batsman.")
            
            # Swap strike for singles/threes
            if runs % 2 != 0:
                scorecard.current_striker, scorecard.current_non_striker = scorecard.current_non_striker, scorecard.current_striker
            
            scorecard.save()

            # --- CHECK FOR TARGET CHASE (WIN CONDITION) ---
            # If 2nd innings and score >= target
            if match.team_b == batting_team and match.scorecard.team_a_runs > 0:
                target = match.scorecard.team_a_runs + 1
                if match.scorecard.team_b_runs >= target:
                    match.status = 'Completed'
                    match.winner = match.team_b
                    match.save()
                    messages.success(request, f"MATCH WON by {match.team_b.name}!")
                    return redirect('dashboard')
            
            # CHECK INNINGS END CONDITIONS (All out logic)
            # ... (Rest of logic remains roughly same but we need to ensure not to duplicate)
            is_all_out = False
            current_wickets = scorecard.team_a_wickets if batting_team == match.team_a else scorecard.team_b_wickets
            
            # Dynamic All Out check: Total Players - 1 (since 2 batsmen needed)
            total_squad_size = batting_team.players.count()
            current_all_out_target = total_squad_size - 1
            
            if current_wickets >= current_all_out_target and total_squad_size > 1:
                is_all_out = True
                messages.info(request, "ALL OUT! Innings Ended.")
            elif total_squad_size <= 1:
                 # Edge case for testing with 1 player
                 if current_wickets >= 1:
                     is_all_out = True

            # Check Over Completion (6 legal balls)
            legal_balls = current_over.balls.filter(is_wide=False, is_no_ball=False).count()
            
            # End Over
            if legal_balls >= 6:
                current_over.completed = True
                current_over.save()
                # Swap strike at end of over
                scorecard.current_striker, scorecard.current_non_striker = scorecard.current_non_striker, scorecard.current_striker
                scorecard.current_bowler = None # Reset bowler selection
                scorecard.save()
            
            # Check Match/Innings End based on Overs or All Out
            # Determine current inning number for check
            current_inning_num_check = 1 if batting_team == match.team_a else 2
            total_overs_completed = Over.objects.filter(match=match, completed=True, inning=current_inning_num_check).count()
            
            if is_all_out or total_overs_completed >= match.overs:
                # Force close current over if exists (e.g. All Out mid-over)
                if current_over:
                    current_over.completed = True
                    current_over.save()

                # Switch Innings Logic
                if match.batting_team == match.team_a:
                    # End First Innings, Start Second
                    match.batting_team = match.team_b # Switch batting team
                    
                    # Reset current state for new innings
                    scorecard.current_striker = None
                    scorecard.current_non_striker = None
                    scorecard.current_bowler = None
                    scorecard.save()
                    match.save()
                    
                    # Reset Overs for new inning display logic (Optional: handle inning number in Over model properly)
                    # For simplicity in this flow, we just let it continue but we need to know it's a new phase
                    messages.success(request, f"Innings Break! {match.team_b.name} needs to bat now.")
                
                else:
                    # End Match (Second Innings Over)
                    match.status = 'Completed'
                    
                    # Determine Winner
                    if scorecard.team_a_runs > scorecard.team_b_runs:
                        match.winner = match.team_a
                    elif scorecard.team_b_runs > scorecard.team_a_runs:
                        match.winner = match.team_b
                    else:
                        match.winner = None # Tie
                    
                    match.save()
                    messages.success(request, "MATCH COMPLETED!")
                    return redirect('dashboard')

        return redirect('match_detail', match_id=match.id)

    # Context Data
    # Context Data - Enriched with Match Specific Stats
    # We want to show runs/wickets for THIS match only, not career totals (unless it's top scorer dashboard)
    
    # Define a helper to annotate players with match stats
    def get_match_players(team):
         players = Player.objects.filter(team=team)
         players_with_stats = []
         for p in players:
             # --- BATTING STATS ---
             # Runs
             match_runs = Ball.objects.filter(over__match=match, batsman=p, is_wide=False).aggregate(Sum('runs'))['runs__sum'] or 0
             p.match_runs = match_runs
             
             # Balls Faced (exclude wides)
             balls_count = Ball.objects.filter(over__match=match, batsman=p, is_wide=False).count()
             p.match_balls_faced = balls_count
             
             # Boundaries
             fours = Ball.objects.filter(over__match=match, batsman=p, runs=4).count()
             sixes = Ball.objects.filter(over__match=match, batsman=p, runs=6).count()
             p.fours = fours
             p.sixes = sixes
             
             # Strike Rate
             if balls_count > 0:
                 sr = (match_runs / balls_count) * 100
                 p.strike_rate = round(sr, 2)
             else:
                 p.strike_rate = 0.0
             
             # Dismissal Info
             dismissal_ball = Ball.objects.filter(over__match=match, batsman=p, is_wicket=True).first()
             if dismissal_ball:
                 p.is_out = True
                 if dismissal_ball.wicket_type == "Bowled":
                     p.dismissal_text = f"b {dismissal_ball.bowler.name}"
                 elif dismissal_ball.wicket_type == "Caught":
                     p.dismissal_text = f"c Sub b {dismissal_ball.bowler.name}" # Simplified catch
                 elif dismissal_ball.wicket_type == "LBW":
                     p.dismissal_text = f"lbw b {dismissal_ball.bowler.name}"
                 elif dismissal_ball.wicket_type == "Run Out":
                     p.dismissal_text = "run out"
                 else:
                     p.dismissal_text = f"b {dismissal_ball.bowler.name}" # Default
             else:
                 p.is_out = False
                 # Check if they have batted (faced balls or are current striker/non-striker)
                 is_batting_now = (scorecard.current_striker == p or scorecard.current_non_striker == p)
                 if is_batting_now:
                     p.dismissal_text = "not out"
                 elif balls_count > 0:
                     p.dismissal_text = "retired hurt" # Simplification for "did bat but not out and not current"
                 else:
                     p.dismissal_text = "" # Did not bat
             
             # --- BOWLING STATS ---
             # Overs Bowled (Legal balls / 6)
             legal_balls_bowled = Ball.objects.filter(over__match=match, bowler=p, is_wide=False, is_no_ball=False).count()
             overs_float = legal_balls_bowled // 6
             balls_remainder = legal_balls_bowled % 6
             p.overs_bowled_display = f"{overs_float}.{balls_remainder}"
             
             # Runs Conceded (include wides/no balls attributed to bowler)
             # Note: Byes/Legbyes usually not bowler's runs but simplifying here: all runs off bowler = bowler's runs
             # Actually, simpler to sum all runs in balls bowled by him
             runs_conceded = Ball.objects.filter(over__match=match, bowler=p).aggregate(Sum('runs'))['runs__sum'] or 0
             # Add extras (1 run per wide/no_ball)
             extras_conceded = Ball.objects.filter(over__match=match, bowler=p).filter(Q(is_wide=True) | Q(is_no_ball=True)).count()
             p.runs_conceded = runs_conceded + extras_conceded
             
             # Wickets
             wickets = Ball.objects.filter(over__match=match, bowler=p, is_wicket=True).exclude(wicket_type='Run Out').count() # Run out not credited to bowler
             p.wickets = wickets
             
             # Economy
             total_overs_for_econ = legal_balls_bowled / 6.0
             if total_overs_for_econ > 0:
                 p.economy = round(p.runs_conceded / total_overs_for_econ, 2)
             else:
                 p.economy = 0.0

             players_with_stats.append(p)
         return players_with_stats

    batting_players = get_match_players(batting_team)
    bowling_team_players_for_stats = get_match_players(bowling_team) # Renamed to avoid confusion with context var
    bowling_players = bowling_team_players_for_stats # Alias for compatibility with template dropdowns
    
    # Calculate Team Extras
    # Determine current inning number
    current_inning_num = 1 if batting_team == match.team_a else 2
    
    # Runs scored via Wide or No Ball in this innings (Batting Team's extras)
    # We need balls bowled BY bowling team
    innings_extras = Ball.objects.filter(over__match=match, over__inning=current_inning_num).filter(Q(is_wide=True) | Q(is_no_ball=True)).count()
    
    # Also need to update current striker/bowler objects in scorecard context...
    # We need to manually annotate these single objects to ensure consistency with the table logic.
    
    def annotate_player_stats(player):
        if not player: return
        # Runs
        player.match_runs = Ball.objects.filter(over__match=match, batsman=player, is_wide=False).aggregate(Sum('runs'))['runs__sum'] or 0
        # Balls
        player.match_balls_faced = Ball.objects.filter(over__match=match, batsman=player, is_wide=False).count()
        # Boundaries
        player.fours = Ball.objects.filter(over__match=match, batsman=player, runs=4).count()
        player.sixes = Ball.objects.filter(over__match=match, batsman=player, runs=6).count()
        # Strike Rate
        if player.match_balls_faced > 0:
            sr = (player.match_runs / player.match_balls_faced) * 100
            player.strike_rate = round(sr, 2)
        else:
             player.strike_rate = 0.0

    if scorecard.current_striker:
         annotate_player_stats(scorecard.current_striker)

    if scorecard.current_non_striker:
         annotate_player_stats(scorecard.current_non_striker)
         
    if scorecard.current_bowler:
         # Annotate Bowler Stats
         p = scorecard.current_bowler
         legal_balls_bowled = Ball.objects.filter(over__match=match, bowler=p, is_wide=False, is_no_ball=False).count()
         overs_float = legal_balls_bowled // 6
         balls_remainder = legal_balls_bowled % 6
         p.overs_bowled_display = f"{overs_float}.{balls_remainder}"
         
         runs_conceded = Ball.objects.filter(over__match=match, bowler=p).aggregate(Sum('runs'))['runs__sum'] or 0
         extras_conceded = Ball.objects.filter(over__match=match, bowler=p).filter(Q(is_wide=True) | Q(is_no_ball=True)).count()
         p.runs_conceded = runs_conceded + extras_conceded
         
         p.wickets = Ball.objects.filter(over__match=match, bowler=p, is_wicket=True).exclude(wicket_type='Run Out').count()
         scorecard.current_bowler = p
    
    # Calculate Overs Display
    
    # Calculate Overs Display
    # Determine current inning number
    
    # Calculate Overs Display
    
    # Filter overs for current match AND current innings (roughly)
    # Since I didn't heavily enforce inning numbers in creation, I will use a simple heuristic:
    # If 2nd inning, count of overs should reset.
    # Actually, let's fix the creation logic to save 'inning' correctly first? 
    # Yes, in `select_bowler` we did `inning=1` hardcoded initially. Let's fix that too.
    
    # ... Fixing the over creation first ...
    
    completed_overs_count = Over.objects.filter(match=match, completed=True, inning=current_inning_num).count()
    current_legal_balls = 0
    if current_over:
        current_legal_balls = current_over.balls.filter(is_wide=False, is_no_ball=False).count()
    
    overs_display = f"{completed_overs_count}.{current_legal_balls}"
    
    # Save overs to correct team field in scorecard model for persistence/viewing
    if batting_team == match.team_a:
        scorecard.team_a_overs = overs_display
    else:
        scorecard.team_b_overs = overs_display
        
    scorecard.save()

    # Calculate Run Rate
    if batting_team == match.team_a:
        current_runs = scorecard.team_a_runs
    else:
        current_runs = scorecard.team_b_runs
    
    total_legal_balls = (completed_overs_count * 6) + current_legal_balls
    total_overs_float = total_legal_balls / 6.0
    
    run_rate = 0.0
    if total_overs_float > 0:
        run_rate = round(current_runs / total_overs_float, 2)

    # Calculate Target and Runs Needed
    target = None
    runs_needed = None
    if current_inning_num == 2:
        if batting_team == match.team_b and match.scorecard.team_a_runs > 0:
             target = match.scorecard.team_a_runs + 1
             runs_needed = target - match.scorecard.team_b_runs
        elif batting_team == match.team_a and match.scorecard.team_b_runs > 0:
             target = match.scorecard.team_b_runs + 1
             runs_needed = target - match.scorecard.team_a_runs

    # --- FULL STATS FOR BOTH TEAMS (for full scorecard) ---
    team_a_players = get_match_players(match.team_a)
    team_b_players = get_match_players(match.team_b)

    # Innings 1 Extras (Team A Batting, Team B Bowling) roughly assuming Team A batted 1st for now
    # Or more accurately: Extras given by Team B (Bowling) = Innings 1 Extras
    # And Extras given by Team A (Bowling) = Innings 2 Extras
    # Note: This assumption holds if Team A is Innings 1. If logic flips, this needs dynamic check.
    # For now, we rely on the view logic where we usually start with Team A.
    
    # Extras conceded by Team B (Innings 1 if A bats first)
    extras_conceded_by_b = Ball.objects.filter(over__match=match, bowler__team=match.team_b).filter(Q(is_wide=True) | Q(is_no_ball=True)).count()
    
    # Extras conceded by Team A (Innings 2 if B bats second)
    extras_conceded_by_a = Ball.objects.filter(over__match=match, bowler__team=match.team_a).filter(Q(is_wide=True) | Q(is_no_ball=True)).count()

    context = {
        'match': match,
        'scorecard': scorecard,
        'batting_team': batting_team,
        'bowling_team': bowling_team,
        'batting_players': batting_players,
        'bowling_players': bowling_players, # Used for dropdowns
        'bowling_team_stats': bowling_team_players_for_stats, # Used for scorecard table
        'current_over': current_over,
        'overs_display': overs_display,
        'run_rate': run_rate,
        'target': target,
        'runs_needed': runs_needed,
        'innings_extras': innings_extras,
        'total_legal_balls': total_legal_balls,
        'balls_remaining': (match.overs * 6) - total_legal_balls if current_inning_num == 2 else None,
        # Full Scorecard Data
        'team_a_players_stats': team_a_players,
        'team_b_players_stats': team_b_players,
        'extras_conceded_by_b': extras_conceded_by_b, # Added to Team A Total
        'extras_conceded_by_a': extras_conceded_by_a, # Added to Team B Total
    }

    return render(request, 'match_detail.html', context)

def signup(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')

        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists')
            return redirect('signup')

        user = User.objects.create_user(username=username, email=email, password=password)
        if first_name:
            user.first_name = first_name
            user.save()
            
        messages.success(request, 'Account created successfully! Please login.')
        return redirect('login')

    # 🔴 THIS LINE IS VERY IMPORTANT
    return render(request, 'signup.html')
        
@login_required
def create_team(request):
    if request.method == 'POST':
        form = TeamForm(request.POST, request.FILES)
        if form.is_valid():
            team = form.save()
            messages.success(request, f"Team '{team.name}' created! Now add players.")
            return redirect('manage_team', team_id=team.id)
    else:
        form = TeamForm()
    return render(request, 'create_team.html', {'form': form})

@login_required
def manage_team(request, team_id):
    team = get_object_or_404(Team, pk=team_id)
    players = team.players.all()
    
    if request.method == 'POST':
        form = PlayerForm(request.POST, request.FILES)
        if form.is_valid():
            player = form.save(commit=False)
            player.team = team
            player.save()
            messages.success(request, f"{player.name} added to {team.name}")
            return redirect('manage_team', team_id=team.id)
    else:
        form = PlayerForm()

    return render(request, 'manage_team.html', {'team': team, 'players': players, 'form': form})

@login_required
def profile_settings(request):
    if request.method == 'POST':
        u_form = UserUpdateForm(request.POST, instance=request.user)
        # Ensure profile exists before updating
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        p_form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)

        if u_form.is_valid() and p_form.is_valid():
            u_form.save()
            p_form.save()
            messages.success(request, f'Your account has been updated!')
            return redirect('profile_settings')

    else:
        u_form = UserUpdateForm(instance=request.user)
        profile, created = UserProfile.objects.get_or_create(user=request.user)
        p_form = ProfileUpdateForm(instance=profile)

    context = {
        'u_form': u_form,
        'p_form': p_form
    }

    return render(request, 'profile_settings.html', context)

