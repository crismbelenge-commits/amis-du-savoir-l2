from functools import wraps
from django.contrib import messages
from django.shortcuts import redirect

def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            profile = getattr(request.user, "member_profile", None)
            if not request.user.is_authenticated:
                return redirect("login")
            if request.user.is_superuser or (profile and profile.role in roles):
                return view(request, *args, **kwargs)
            messages.error(request, "Vous n'avez pas l'autorisation d'accéder à cette page.")
            return redirect("dashboard")
        return wrapped
    return decorator

def staff_or_treasurer(user):
    profile = getattr(user, "member_profile", None)
    return user.is_superuser or (profile and profile.role in ("ADMIN", "TREASURER"))
