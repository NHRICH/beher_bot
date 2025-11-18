"""Gatekeeper service for membership expiration checks and channel management."""
import logging
from typing import Optional
from telegram import Bot
from django.conf import settings
from django.utils import timezone
from asgiref.sync import sync_to_async

logger = logging.getLogger(__name__)


@sync_to_async
def get_expired_memberships():
    """Get all user profiles with expired memberships."""
    from myapp.models import UserProfile
    now = timezone.now()
    return list(
        UserProfile.objects.filter(
            membership_end_date__lt=now,
            membership_tier__in=['vip', 'diamond'],
            telegram_chat_id__isnull=False
        )
    )


@sync_to_async
def get_user_profile_by_telegram_id(telegram_id: int):
    """Get UserProfile by telegram_chat_id."""
    from myapp.models import UserProfile
    try:
        return UserProfile.objects.get(telegram_chat_id=telegram_id)
    except UserProfile.DoesNotExist:
        return None


async def check_membership_and_generate_invite(
    bot: Bot,
    profile,
    chat_id: int
) -> Optional[str]:
    """
    Check if user has active VIP/Diamond membership and generate invite link.
    
    Returns invite link if eligible, None otherwise.
    """
    try:
        # Check membership tier
        if profile.membership_tier not in ['vip', 'diamond']:
            logger.info(f"User {profile.user.username} not eligible: tier is {profile.membership_tier}")
            return None
        
        # Check if membership is active
        if not profile.is_membership_active():
            logger.info(f"User {profile.user.username} membership expired")
            return None
        
        # Generate invite link
        vip_channel_id = settings.VIP_CHANNEL_ID
        if not vip_channel_id:
            logger.error("VIP_CHANNEL_ID not configured")
            return None
        
        # Create invite link (valid for 24 hours, one-time use)
        invite_link = await bot.create_chat_invite_link(
            chat_id=int(vip_channel_id),
            name=f"Invite for {profile.user.username}",
            expire_date=timezone.now() + timezone.timedelta(hours=24),
            creates_join_request=False,
            member_limit=1
        )
        
        logger.info(f"Generated invite link for user {profile.user.username}")
        return invite_link.invite_link
        
    except Exception as e:
        logger.error(f"Error generating invite link: {e}", exc_info=True)
        return None


async def check_and_remove_expired_members(bot: Bot):
    """
    Check for expired memberships and remove users from VIP channel.
    This should be called periodically.
    """
    try:
        expired_profiles = await get_expired_memberships()
        vip_channel_id = settings.VIP_CHANNEL_ID
        
        if not vip_channel_id:
            logger.warning("VIP_CHANNEL_ID not configured, skipping expired member check")
            return
        
        vip_channel_id = int(vip_channel_id)
        
        for profile in expired_profiles:
            try:
                # Try to ban the user from the channel
                await bot.ban_chat_member(
                    chat_id=vip_channel_id,
                    user_id=profile.telegram_chat_id,
                    until_date=timezone.now() + timezone.timedelta(days=1)
                )
                logger.info(
                    f"Removed expired member {profile.user.username} "
                    f"(chat_id: {profile.telegram_chat_id}) from VIP channel"
                )
                
                # Notify user
                try:
                    await bot.send_message(
                        chat_id=profile.telegram_chat_id,
                        text=(
                            "⚠️ Your VIP/Diamond membership has expired.\n\n"
                            "You have been removed from the VIP channel. "
                            "Please renew your membership to regain access."
                        )
                    )
                except Exception as e:
                    logger.warning(f"Could not notify user {profile.user.username}: {e}")
                    
            except Exception as e:
                logger.error(
                    f"Error removing user {profile.user.username} from channel: {e}",
                    exc_info=True
                )
                
    except Exception as e:
        logger.error(f"Error in check_and_remove_expired_members: {e}", exc_info=True)

