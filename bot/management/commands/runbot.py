"""Django management command to run the Telegram bot."""
import asyncio
import logging
from django.core.management.base import BaseCommand
from django.conf import settings
from telegram.ext import Application, CommandHandler, CallbackQueryHandler

from bot.handlers.handlers import (
    start_command,
    help_command,
    link_command,
    get_invite_command,
    search_command,
    payment_approve_callback,
    payment_reject_callback,
    error_handler,
)
from bot.signals import set_bot_instance
from bot.services.gatekeeper import check_and_remove_expired_members

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """Management command to run the Telegram bot."""
    help = 'Run the Telegram bot'

    def add_arguments(self, parser):
        parser.add_argument(
            '--check-expired',
            action='store_true',
            help='Check and remove expired memberships, then exit',
        )

    def handle(self, *args, **options):
        """Handle the command."""
        if options['check_expired']:
            # Run one-time expired membership check
            asyncio.run(self.check_expired_memberships())
            return
        
        # Run the bot
        asyncio.run(self.run_bot())

    async def check_expired_memberships(self):
        """Check and remove expired memberships."""
        self.stdout.write("Checking for expired memberships...")
        
        try:
            # Initialize bot application
            application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()
            bot = application.bot
            
            # Check expired members
            await check_and_remove_expired_members(bot)
            self.stdout.write(self.style.SUCCESS("Expired membership check completed."))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error checking expired memberships: {e}"))
            logger.error(f"Error in check_expired_memberships: {e}", exc_info=True)

    async def run_bot(self):
        """Run the Telegram bot."""
        self.stdout.write("Starting Telegram bot...")
        
        # Validate configuration
        if not settings.TELEGRAM_BOT_TOKEN:
            self.stdout.write(
                self.style.ERROR("TELEGRAM_BOT_TOKEN not set in environment variables")
            )
            return
        
        try:
            # Build application
            application = Application.builder().token(settings.TELEGRAM_BOT_TOKEN).build()
            
            # Set bot instance for signals
            set_bot_instance(application.bot)
            
            # Register handlers
            application.add_handler(CommandHandler("start", start_command))
            application.add_handler(CommandHandler("help", help_command))
            application.add_handler(CommandHandler("link", link_command))
            application.add_handler(CommandHandler("get_invite", get_invite_command))
            application.add_handler(CommandHandler("search", search_command))
            
            # Register callback handlers
            application.add_handler(
                CallbackQueryHandler(
                    payment_approve_callback,
                    pattern=r"^payment_approve_\d+$"
                )
            )
            application.add_handler(
                CallbackQueryHandler(
                    payment_reject_callback,
                    pattern=r"^payment_reject_\d+$"
                )
            )
            
            # Register error handler
            application.add_error_handler(error_handler)
            
            self.stdout.write(self.style.SUCCESS("Bot started successfully!"))
            self.stdout.write("Press Ctrl+C to stop the bot.")
            
            # Start polling
            await application.run_polling(
                allowed_updates=["message", "callback_query"],
                drop_pending_updates=True
            )
            
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("\nBot stopped by user."))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error running bot: {e}"))
            logger.error(f"Error in run_bot: {e}", exc_info=True)
            raise

