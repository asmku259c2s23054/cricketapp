from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login

def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('dashboard')
    else:
        form = UserCreationForm()
    
    # Add bootstrap class to form fields
    for field in form.fields.values():
        field.widget.attrs['class'] = 'form-control bg-dark text-white border-secondary'

    return render(request, 'signup.html', {'form': form})
