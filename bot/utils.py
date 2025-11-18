"""Utility functions for the Telegram bot."""
import logging
from asgiref.sync import sync_to_async
from typing import Optional

logger = logging.getLogger(__name__)


def async_db_operation(func):
    """Decorator to convert sync Django ORM operations to async."""
    async def wrapper(*args, **kwargs):
        return await sync_to_async(func)(*args, **kwargs)
    return wrapper


@sync_to_async
def get_user_profile_by_token(token: str):
    """Get UserProfile by linking token."""
    from myapp.models import UserProfile
    try:
        return UserProfile.objects.get(linking_token=token)
    except UserProfile.DoesNotExist:
        return None


@sync_to_async
def get_user_profile_by_telegram_id(telegram_id: int):
    """Get UserProfile by telegram_chat_id."""
    from myapp.models import UserProfile
    try:
        return UserProfile.objects.get(telegram_chat_id=telegram_id)
    except UserProfile.DoesNotExist:
        return None


@sync_to_async
def update_user_telegram_id(profile, telegram_id: int):
    """Update user's telegram_chat_id."""
    profile.telegram_chat_id = telegram_id
    profile.save(update_fields=['telegram_chat_id'])


@sync_to_async
def get_payment_proof(payment_id: int):
    """Get PaymentProof by ID."""
    from myapp.models import PaymentProof
    try:
        return PaymentProof.objects.get(id=payment_id)
    except PaymentProof.DoesNotExist:
        return None


@sync_to_async
def get_videos_by_keyword(keyword: str, limit: int = 3):
    """Search videos by keyword in title."""
    from myapp.models import Video
    return list(Video.objects.filter(title__icontains=keyword, is_active=True)[:limit])


@sync_to_async
def get_user_by_id(user_id: int):
    """Get User by ID."""
    from django.contrib.auth.models import User
    try:
        return User.objects.get(id=user_id)
    except User.DoesNotExist:
        return None

