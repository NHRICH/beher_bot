"""Command and callback handlers for Telegram bot."""
import logging
from typing import Optional
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from django.conf import settings
from django.utils import timezone

from bot.utils import (
    get_user_profile_by_token,
    get_user_profile_by_telegram_id,
    update_user_telegram_id,
    get_payment_proof,
    get_videos_by_keyword,
    get_user_by_id,
)
from bot.handlers.keyboards import get_payment_approval_keyboard
from bot.services.gatekeeper import check_membership_and_generate_invite

logger = logging.getLogger(__name__)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command."""
    user = update.effective_user
    chat_id = update.effective_chat.id
    
    try:
        welcome_message = (
            "👋 Welcome to Beherbest Video Platform Bot!\n\n"
            "Available commands:\n"
            "/link <token> - Link your account\n"
            "/get_invite - Get VIP channel invite (VIP/Diamond members only)\n"
            "/search <keyword> - Search for videos\n"
            "/help - Show help message"
        )
        await update.message.reply_text(welcome_message)
        logger.info(f"User {user.id} ({user.username}) started the bot")
    except Exception as e:
        logger.error(f"Error in start_command: {e}", exc_info=True)
        await update.message.reply_text("❌ An error occurred. Please try again later.")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    help_text = (
        "📚 Beherbest Bot Help\n\n"
        "Commands:\n"
        "• /link <token> - Link your Telegram account to your website account\n"
        "• /get_invite - Get an invite link to the VIP channel (VIP/Diamond members)\n"
        "• /search <keyword> - Search for videos by title\n"
        "• /help - Show this help message\n\n"
        "To get your linking token, visit your profile on the website."
    )
    await update.message.reply_text(help_text)


async def link_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /link <token> command for account linking."""
    user = update.effective_user
    chat_id = update.effective_chat.id
    
    if not context.args or len(context.args) == 0:
        await update.message.reply_text(
            "❌ Usage: /link <token>\n\n"
            "Please provide your linking token from the website."
        )
        return
    
    token = context.args[0].strip()
    
    try:
        # Get user profile by token
        profile = await get_user_profile_by_token(token)
        
        if not profile:
            await update.message.reply_text(
                "❌ Invalid or expired token. Please check your token and try again."
            )
            logger.warning(f"Invalid linking token attempted by user {user.id}: {token[:10]}...")
            return
        
        # Check if token is already linked to another Telegram account
        if profile.telegram_chat_id and profile.telegram_chat_id != chat_id:
            await update.message.reply_text(
                "❌ This account is already linked to another Telegram account. "
                "Please contact support if you need to change the link."
            )
            logger.warning(
                f"Token already linked to different account. Token: {token[:10]}..., "
                f"Existing chat_id: {profile.telegram_chat_id}, Attempted chat_id: {chat_id}"
            )
            return
        
        # Link the account
        await update_user_telegram_id(profile, chat_id)
        
        success_message = (
            f"✅ Account linked successfully!\n\n"
            f"Username: {profile.user.username}\n"
            f"Membership: {profile.get_membership_tier_display()}\n\n"
            f"You will now receive notifications about your account on Telegram."
        )
        await update.message.reply_text(success_message)
        logger.info(
            f"Account linked: User {profile.user.username} (ID: {profile.user.id}) "
            f"linked to Telegram chat {chat_id}"
        )
        
    except Exception as e:
        logger.error(f"Error in link_command: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ An error occurred while linking your account. Please try again later."
        )


async def get_invite_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /get_invite command for VIP channel invite."""
    user = update.effective_user
    chat_id = update.effective_chat.id
    
    try:
        # Get user profile
        profile = await get_user_profile_by_telegram_id(chat_id)
        
        if not profile:
            await update.message.reply_text(
                "❌ Your Telegram account is not linked. Please use /link <token> to link your account first."
            )
            return
        
        # Check membership and generate invite
        invite_link = await check_membership_and_generate_invite(
            context.bot, profile, chat_id
        )
        
        if invite_link:
            await update.message.reply_text(
                f"🔗 Your VIP channel invite link:\n\n{invite_link}\n\n"
                f"This link is valid for 24 hours and can be used once."
            )
        else:
            await update.message.reply_text(
                "❌ You need an active VIP or Diamond membership to access the VIP channel.\n\n"
                "Please upgrade your membership on the website."
            )
            
    except Exception as e:
        logger.error(f"Error in get_invite_command: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ An error occurred while generating the invite link. Please try again later."
        )


async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /search <keyword> command for video search."""
    if not context.args or len(context.args) == 0:
        await update.message.reply_text(
            "❌ Usage: /search <keyword>\n\n"
            "Example: /search tutorial"
        )
        return
    
    keyword = " ".join(context.args)
    
    try:
        videos = await get_videos_by_keyword(keyword, limit=3)
        
        if not videos:
            await update.message.reply_text(
                f"❌ No videos found for '{keyword}'. Try a different search term."
            )
            return
        
        website_url = settings.WEBSITE_BASE_URL
        message_parts = [f"🔍 Search results for '{keyword}':\n"]
        
        for video in videos:
            video_url = f"{website_url}/video/{video.id}/" if hasattr(video, 'id') else website_url
            message_parts.append(f"• {video.title}")
            message_parts.append(f"  {video_url}\n")
        
        if len(message_parts) > 1:
            message_parts.append(f"\nShowing {len(videos)} result(s).")
        
        await update.message.reply_text("\n".join(message_parts))
        logger.info(f"Search performed: '{keyword}' returned {len(videos)} results")
        
    except Exception as e:
        logger.error(f"Error in search_command: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ An error occurred while searching. Please try again later."
        )


async def payment_approve_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle payment approval callback."""
    query = update.callback_query
    if not query:
        return
    
    try:
        await query.answer()
    except Exception as e:
        logger.error(f"Error answering callback query: {e}")
        return
    
    # Check if user is admin
    try:
        admin_id = int(settings.ADMIN_TELEGRAM_ID) if settings.ADMIN_TELEGRAM_ID else None
        if not admin_id or query.from_user.id != admin_id:
            await query.answer("❌ Only admins can approve payments.", show_alert=True)
            return
    except (ValueError, AttributeError) as e:
        logger.error(f"Error checking admin ID: {e}")
        await query.answer("❌ Configuration error.", show_alert=True)
        return
    
    try:
        # Extract payment ID from callback data
        try:
            payment_id = int(query.data.split('_')[2])
        except (IndexError, ValueError) as e:
            logger.error(f"Error parsing payment ID from callback data: {e}")
            await query.answer("❌ Invalid payment ID.", show_alert=True)
            return
        
        # Get payment proof
        payment = await get_payment_proof(payment_id)
        
        if not payment:
            await query.answer("❌ Payment proof not found.", show_alert=True)
            return
        
        if payment.status != 'pending':
            await query.answer(f"❌ Payment is already {payment.status}.", show_alert=True)
            return
        
        # Approve payment (using sync_to_async for model method)
        from asgiref.sync import sync_to_async
        # Get admin user by telegram_chat_id
        admin_profile = await get_user_profile_by_telegram_id(query.from_user.id)
        admin_user = admin_profile.user if admin_profile else None
        if not admin_user:
            # Fallback: get first superuser
            from django.contrib.auth.models import User
            admin_user = await sync_to_async(User.objects.filter(is_superuser=True).first)()
        
        if admin_user:
            try:
                await sync_to_async(payment.approve)(admin_user)
            except Exception as e:
                logger.error(f"Error approving payment: {e}", exc_info=True)
                await query.answer("❌ Error approving payment.", show_alert=True)
                return
            
            # Notify user
            if hasattr(payment.user, 'profile') and payment.user.profile.telegram_chat_id:
                try:
                    notification = (
                        f"✅ Your payment has been approved!\n\n"
                        f"Plan: {payment.requested_tier.title()}\n"
                        f"Membership: {payment.requested_tier.title()}\n"
                        f"Your membership is now active."
                    )
                    await context.bot.send_message(
                        chat_id=payment.user.profile.telegram_chat_id,
                        text=notification
                    )
                    logger.info(f"Approval notification sent to user {payment.user.id}")
                except Exception as e:
                    logger.error(f"Error sending approval notification to user: {e}", exc_info=True)
            
            try:
                await query.edit_message_text(
                    f"✅ Payment #{payment_id} approved successfully.\n\n"
                    f"User: {payment.user.username}\n"
                    f"Plan: {payment.requested_tier.title()}\n"
                    f"User has been notified."
                )
            except Exception as e:
                logger.error(f"Error editing message: {e}")
            
            logger.info(f"Payment {payment_id} approved by admin {query.from_user.id}")
        else:
            await query.answer("❌ Could not find admin user.", show_alert=True)
            
    except Exception as e:
        logger.error(f"Error in payment_approve_callback: {e}", exc_info=True)
        try:
            await query.answer("❌ An error occurred.", show_alert=True)
        except:
            pass


async def payment_reject_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle payment rejection callback."""
    query = update.callback_query
    if not query:
        return
    
    try:
        await query.answer()
    except Exception as e:
        logger.error(f"Error answering callback query: {e}")
        return
    
    # Check if user is admin
    try:
        admin_id = int(settings.ADMIN_TELEGRAM_ID) if settings.ADMIN_TELEGRAM_ID else None
        if not admin_id or query.from_user.id != admin_id:
            await query.answer("❌ Only admins can reject payments.", show_alert=True)
            return
    except (ValueError, AttributeError) as e:
        logger.error(f"Error checking admin ID: {e}")
        await query.answer("❌ Configuration error.", show_alert=True)
        return
    
    try:
        # Extract payment ID from callback data
        try:
            payment_id = int(query.data.split('_')[2])
        except (IndexError, ValueError) as e:
            logger.error(f"Error parsing payment ID from callback data: {e}")
            await query.answer("❌ Invalid payment ID.", show_alert=True)
            return
        
        # Get payment proof
        payment = await get_payment_proof(payment_id)
        
        if not payment:
            await query.answer("❌ Payment proof not found.", show_alert=True)
            return
        
        if payment.status != 'pending':
            await query.answer(f"❌ Payment is already {payment.status}.", show_alert=True)
            return
        
        # Reject payment
        from asgiref.sync import sync_to_async
        # Get admin user by telegram_chat_id
        admin_profile = await get_user_profile_by_telegram_id(query.from_user.id)
        admin_user = admin_profile.user if admin_profile else None
        if not admin_user:
            # Fallback: get first superuser
            from django.contrib.auth.models import User
            admin_user = await sync_to_async(User.objects.filter(is_superuser=True).first)()
        
        if admin_user:
            try:
                await sync_to_async(payment.reject)(admin_user, "Rejected via Telegram bot")
            except Exception as e:
                logger.error(f"Error rejecting payment: {e}", exc_info=True)
                await query.answer("❌ Error rejecting payment.", show_alert=True)
                return
            
            # Notify user
            if hasattr(payment.user, 'profile') and payment.user.profile.telegram_chat_id:
                try:
                    notification = (
                        f"❌ Your payment proof has been rejected.\n\n"
                        f"Please check your payment details and try again, "
                        f"or contact support if you believe this is an error."
                    )
                    await context.bot.send_message(
                        chat_id=payment.user.profile.telegram_chat_id,
                        text=notification
                    )
                    logger.info(f"Rejection notification sent to user {payment.user.id}")
                except Exception as e:
                    logger.error(f"Error sending rejection notification to user: {e}", exc_info=True)
            
            try:
                await query.edit_message_text(
                    f"❌ Payment #{payment_id} rejected.\n\n"
                    f"User: {payment.user.username}\n"
                    f"User has been notified."
                )
            except Exception as e:
                logger.error(f"Error editing message: {e}")
            
            logger.info(f"Payment {payment_id} rejected by admin {query.from_user.id}")
        else:
            await query.answer("❌ Could not find admin user.", show_alert=True)
            
    except Exception as e:
        logger.error(f"Error in payment_reject_callback: {e}", exc_info=True)
        try:
            await query.answer("❌ An error occurred.", show_alert=True)
        except:
            pass


async def error_handler(update: Optional[Update], context: ContextTypes.DEFAULT_TYPE):
    """Handle errors in the bot."""
    logger.error(f"Update {update} caused error {context.error}", exc_info=True)
    
    if update and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ An error occurred. Please try again or use /help"
            )
        except Exception as e:
            logger.error(f"Failed to send error message: {e}")

