"""Django signals for bot notifications."""
import logging
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.conf import settings
from asgiref.sync import sync_to_async
import asyncio

logger = logging.getLogger(__name__)

# Global bot instance (will be set by runbot command)
_bot_instance = None


def set_bot_instance(bot):
    """Set the global bot instance for signal handlers."""
    global _bot_instance
    _bot_instance = bot


async def send_payment_notification_to_admin(payment_proof):
    """Send payment proof notification to admin via Telegram."""
    if not _bot_instance:
        logger.warning("Bot instance not set, cannot send payment notification")
        return
    
    try:
        admin_id = settings.ADMIN_TELEGRAM_ID
        if not admin_id:
            logger.warning("ADMIN_TELEGRAM_ID not configured")
            return
        
        admin_id = int(admin_id)
        
        # Prepare message
        message_text = (
            f"💰 New Payment Proof\n\n"
            f"User: {payment_proof.user.username}\n"
            f"Plan: {payment_proof.requested_tier.title()}\n"
            f"Amount: ${payment_proof.get_amount()}\n"
            f"Date: {payment_proof.uploaded_at.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Payment ID: #{payment_proof.id}"
        )
        
        # Send image if available
        if payment_proof.image:
            try:
                from bot.handlers.keyboards import get_payment_approval_keyboard
                
                # Get full URL for image
                image_url = payment_proof.image.url
                if not image_url.startswith('http'):
                    # Construct full URL if relative
                    base_url = settings.WEBSITE_BASE_URL.rstrip('/')
                    if not image_url.startswith('/'):
                        image_url = '/' + image_url
                    image_url = base_url + image_url
                
                # Try to send photo with caption and keyboard
                try:
                    await _bot_instance.send_photo(
                        chat_id=admin_id,
                        photo=image_url,
                        caption=message_text,
                        reply_markup=get_payment_approval_keyboard(payment_proof.id)
                    )
                    logger.info(f"Payment notification sent to admin for payment #{payment_proof.id}")
                except Exception as photo_error:
                    logger.warning(
                        f"Could not send photo, falling back to text message: {photo_error}"
                    )
                    # Fallback to text message with image URL
                    await _bot_instance.send_message(
                        chat_id=admin_id,
                        text=message_text + f"\n\nImage URL: {image_url}",
                        reply_markup=get_payment_approval_keyboard(payment_proof.id)
                    )
            except Exception as e:
                logger.error(f"Error sending payment image: {e}", exc_info=True)
                # Final fallback to text message without image
                try:
                    from bot.handlers.keyboards import get_payment_approval_keyboard
                    await _bot_instance.send_message(
                        chat_id=admin_id,
                        text=message_text + f"\n\nImage: {payment_proof.image.url if payment_proof.image else 'N/A'}",
                        reply_markup=get_payment_approval_keyboard(payment_proof.id)
                    )
                except Exception as fallback_error:
                    logger.error(f"Error in fallback message sending: {fallback_error}", exc_info=True)
        else:
            # No image, send text only
            from bot.handlers.keyboards import get_payment_approval_keyboard
            await _bot_instance.send_message(
                chat_id=admin_id,
                text=message_text,
                reply_markup=get_payment_approval_keyboard(payment_proof.id)
            )
            
    except Exception as e:
        logger.error(f"Error sending payment notification: {e}", exc_info=True)


@receiver(post_save, sender='myapp.PaymentProof')
def payment_proof_post_save(sender, instance, created, **kwargs):
    """
    Signal receiver for PaymentProof post_save.
    Sends notification to admin when new payment proof is created.
    """
    # Only notify for new pending payments
    if created and instance.status == 'pending':
        try:
            # Try to get existing event loop
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If loop is already running, schedule the coroutine
                    asyncio.create_task(send_payment_notification_to_admin(instance))
                else:
                    # Loop exists but not running, run the coroutine
                    loop.run_until_complete(send_payment_notification_to_admin(instance))
            except RuntimeError:
                # No event loop exists, create a new one
                try:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    loop.run_until_complete(send_payment_notification_to_admin(instance))
                    loop.close()
                except Exception as e:
                    logger.error(
                        f"Error creating event loop for payment notification: {e}",
                        exc_info=True
                    )
        except Exception as e:
            logger.error(
                f"Error in payment_proof_post_save signal handler: {e}",
                exc_info=True
            )

