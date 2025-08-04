from django.shortcuts import redirect
from django.contrib import messages
from .models import Subscription

def subscription_required(view_func):
    def _wrapped(request, *args, **kwargs):
        try:
            sub = request.user.subscription
        except Subscription.DoesNotExist:
            messages.warning(request, "Please choose a plan to continue.")
            return redirect('home')
        if not sub.is_active():
            sub.delete()  # expire it
            messages.warning(request, "Your Free plan has expired. Please choose a plan.")
            return redirect('home')
        return view_func(request, *args, **kwargs)
    return _wrapped
