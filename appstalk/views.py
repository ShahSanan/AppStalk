from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone
from django.db.models import Count, Q
from django.contrib.auth.models import User
from django.db.models import Q # <-- Import Q objects
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
import json
import uuid
from datetime import timedelta # <-- Added missing import
from channels.layers import get_channel_layer # Import
from asgiref.sync import async_to_sync       # Import
from .models import ProjectRoom, Message, Subscription
from .decorators import subscription_required
from django.urls import reverse # Need this
from django.contrib.auth import login # Need this
from .models import ProjectRoom, Message, Subscription, ClientInvitation # Add ClientInvitation
#from .forms import InvitationSignUpForm # We'll create this form

# --- Helper Function (Optional but good practice) ---
def get_room_for_user(room_id, user):
    """
    Helper to get a room if the user is either the freelancer or the client.
    Raises 404 if the room doesn't exist or the user doesn't have access.
    """
    return get_object_or_404(
        ProjectRoom,
        Q(room_id=room_id) & (Q(freelancer=user) | Q(client_user=user))
    )

# --- Views ---

@login_required
def home(request):
    # if user already has active subscription, send to dashboard
    try:
        # Check if the related object exists before accessing it
        if hasattr(request.user, 'subscription') and request.user.subscription.is_active():
            return redirect('dashboard')
    except Subscription.DoesNotExist:
        # This exception shouldn't strictly be needed with hasattr,
        # but good for robustness if the relationship might be inconsistent.
        pass
    # Removed the try/except around the subscription check, as hasattr is safer.
    # Check if the subscription relation exists first.
    # subscription = getattr(request.user, 'subscription', None)
    # if subscription and subscription.is_active():
    #      return redirect('dashboard')

    return render(request, 'index.html')


def signup_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save() # Save the user
            messages.success(request, 'Account created! You can now log in.')
            # Redirect to the *login URL name*, not a template name
            return redirect('login')
        else:
            # It's helpful to show the specific form errors
            # messages.error(request, 'Please correct the errors below.') - This is generic
            pass # The template will render form.errors
    else:
        form = UserCreationForm()

    return render(request, 'signup.html', {'form': form})


@login_required
@login_required
def subscribe_free(request):
    user = request.user # This is the freelancer logged in
    sub, created = Subscription.objects.get_or_create(
        user=user,
        defaults={'plan': 'free', 'activated_at': timezone.now()}
    )

    if not created:
        if not sub.is_active():
            sub.activated_at = timezone.now()
            sub.save()
            messages.success(request, "Your Free plan has been re‑activated for another 30 days.")
        else:
            messages.info(request, "Your Free plan is already active.")
    else:
        messages.success(request, "Free plan activated for 30 days!")

    # --- Seed Test Client Room (Only if none exists for this freelancer) ---
    if not ProjectRoom.objects.filter(freelancer=user).exists():

        test_client_username = 'testclient'
        test_client_password = 'password123'

        client_user, client_created = User.objects.get_or_create(
            username=test_client_username,
            defaults={'email': f'{test_client_username}@example.com'}
        )
        if client_created:
            client_user.set_password(test_client_password)
            client_user.save()
            print(f"Created test client user: {test_client_username} / {test_client_password}")

        # --- FIXED LINE BELOW ---
        # Create the room linking the freelancer and the test client
        # The 'name' argument has been REMOVED
        room = ProjectRoom.objects.create(
            room_id=uuid.uuid4().hex[:8],
            freelancer=user,
            client_user=client_user
            # No 'name' field here anymore!
        )
        # --- END OF FIX ---

        # Seed a welcome message
        Message.objects.create(
            room=room,
            sender=user,
            text=f'👋 Welcome! This is a test room with the client "{test_client_username}". You can log in as this user in another browser/incognito tab to test.'
        )

        messages.info(request, f"A test project room has been created. To test the chat from the client side, log in with Username: '{test_client_username}' and Password: '{test_client_password}' in an incognito window.")

    return redirect('dashboard')



@login_required
@subscription_required
def dashboard(request):
    # Show rooms where the user is EITHER the freelancer OR the client
    rooms = (
      ProjectRoom.objects
        .filter(Q(freelancer=request.user) | Q(client_user=request.user))
        .annotate(
          unread_count=Count(
            'messages',
            filter=Q(messages__is_read=False) & ~Q(messages__sender=request.user),
          )
        )
        .order_by('-created_at')
    )
    return render(request, 'dashboard.html', {'rooms': rooms})

@login_required
@subscription_required
def room_detail(request, room_id):
    # 1) fetch the room
    room = get_object_or_404(ProjectRoom, room_id=room_id)

    # 2) ensure the logged‑in user is one of the participants
    if request.user not in (room.freelancer, room.client_user):
        return redirect('dashboard')
        # --- Mark incoming messages as read ---
    room.messages.filter(is_read=False).exclude(sender=request.user).update(is_read=True)
    # 3) grab the messages in chronological order
    messages_qs = room.messages.order_by('timestamp')

    # 4) define client_email safely (fallback if no client_user)
    if room.client_user:
        client_email = room.client_user.email
    else:
        client_email = 'No client assigned'

    # 5) pass *only* the variables we need
    return render(request, 'room_detail.html', {
        'room': room,
        'messages': messages_qs,
        'client_email': client_email,
    })

@csrf_exempt # Keep csrf_exempt ONLY if you understand the risks and have alternatives (e.g., token auth) or are using it for specific API clients. For browser-based JS, prefer standard CSRF protection.
@require_POST
@login_required
@subscription_required
def api_send_message(request, room_id):
    """
    Accepts JSON { text: "..." }, saves a Message if the user is part of the room,
    and returns its data.
    """
    try:
        payload = json.loads(request.body)
        text = payload.get('text', '').strip()
        if not text:
            return JsonResponse({'error': 'Empty message'}, status=400)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    # Get the room ensuring the user is part of it
    # room = get_object_or_404(ProjectRoom, Q(room_id=room_id) & (Q(freelancer=request.user) | Q(client_user=request.user)))
    # Using the helper function:
    room = get_room_for_user(room_id, request.user)


    # Check if user can post (e.g., maybe only specific roles can post?)
    # For now, assuming both freelancer and client can post.

    msg = Message.objects.create(room=room, sender=request.user, text=text)
    return JsonResponse({
        'id': msg.id,
        'sender_username': msg.sender.username, # Include sender username
        'text': msg.text,
        'timestamp': msg.timestamp.isoformat() # Use ISO format standard
    }, status=201)


@csrf_exempt # See comment above
@require_POST
@login_required
@subscription_required
def api_clear_chat(request, room_id):
    room = get_object_or_404(ProjectRoom, room_id=room_id, freelancer=request.user)
    count, _ = room.messages.all().delete()

    # --- Send WebSocket Signal ---
    channel_layer = get_channel_layer()
    group_name = f'chat_{room_id}'
    async_to_sync(channel_layer.group_send)(
        group_name,
        {
            'type': 'chat_cleared', # New custom type
            'cleared_by': request.user.username
        }
    )
    # --- End Signal ---

    return JsonResponse({'status': 'cleared', 'messages_deleted': count}, status=200)



from .forms import IntegrationLabsConfigForm, InviteLinkForm
from .models import IntegrationLabsConfig, ClientInvitation
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.conf import settings
import requests

@login_required
def set_api_key(request):
    user = request.user
    config, created = IntegrationLabsConfig.objects.get_or_create(user=user)

    if request.method == 'POST':
        form = IntegrationLabsConfigForm(request.POST)
        if form.is_valid():
            config.api_key = form.cleaned_data['api_key']
            config.save()
            messages.success(request, "API Key saved successfully!")
    else:
        form = IntegrationLabsConfigForm(initial={'api_key': config.api_key})

    return render(request, 'set_api_key.html', {'form': form})

from django.contrib.auth import login as auth_login
from django.contrib.auth.forms import AuthenticationForm
@login_required
def generate_client_invite(request):
    inv = ClientInvitation.objects.create(
    inviting_freelancer=request.user,
    expires_at=timezone.now() + timedelta(days=7)
)
    invite_url = request.build_absolute_uri(reverse('accept_invite', args=[str(inv.token)]))
    return render(request, 'invite_generated.html', {'invite_url': invite_url})

def accept_invite(request, token):
    inv = get_object_or_404(ClientInvitation, token=token)
    if not inv.is_valid():
        messages.error(request, "This invitation has expired or already been used.")
        return redirect('home')

    # Prepare both forms
    login_form  = AuthenticationForm(request, data=request.POST or None, prefix='login')
    signup_form = UserCreationForm(request.POST or None, prefix='signup')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'login' and login_form.is_valid():
            user = login_form.get_user()
            auth_login(request, user)
        elif action == 'signup' and signup_form.is_valid():
            user = signup_form.save()
            auth_login(request, user)
        else:
            # invalid submission: let template show form errors
            pass

        # If either form produced a valid user, link them and redirect
        if request.user.is_authenticated and not inv.accepted_at:
            inv.accepted_by_client = request.user
            inv.accepted_at = timezone.now()
            inv.save()

            ProjectRoom.objects.get_or_create(
                freelancer=inv.inviting_freelancer,
                client_user=request.user,
                defaults={'room_id': uuid.uuid4().hex[:8]}
            )
            return redirect('dashboard')

    return render(request, 'accept_invite.html', {
        'login_form':  login_form,
        'signup_form': signup_form,
    })
def about(request):
    return render(request, 'about.html')
import json
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from .models import ProjectRoom as Room
from django.contrib.auth.decorators import login_required

@login_required
@require_POST # Ensures this view only accepts POST requests
def send_message_in_room(request, room_id):
    room = Room.objects.get(room_id=room_id)
    user = request.user
    broadcast_data = {}

    # Handle FILE upload
    if 'attachment' in request.FILES:
        file = request.FILES['attachment']
        message = Message.objects.create(
            room=room,
            sender=user,
            attachment=file,
            file_name=file.name,
            mime_type=file.content_type
        )
        # Prepare data to be broadcasted via WebSocket
        broadcast_data = {
            'type': 'file_message',
            'username': user.username,
            'filename': message.file_name,
            'mimeType': message.mime_type,
            'url': message.attachment.url, # The URL to access the file
            'timestamp': message.timestamp.isoformat(),
        }
    # Handle TEXT message
    else:
        try:
            data = json.loads(request.body)
            text = data.get('text')
            if text:
                message = Message.objects.create(room=room, sender=user, text=text)
                broadcast_data = {
                    'type': 'text_message',
                    'message': text,
                    'username': user.username,
                    'timestamp': message.timestamp.isoformat(),
                }
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON'}, status=400)

    # If a message was created, broadcast it
    if broadcast_data:
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"chat_{room_id}",
            {
                "type": "chat.message", # This corresponds to a method in your consumer
                "message_data": broadcast_data,
            },
        )
        return JsonResponse({'status': 'ok'})

    return JsonResponse({'error': 'No message content or file provided'}, status=400)