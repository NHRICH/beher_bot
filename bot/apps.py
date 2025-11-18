from django.apps import AppConfig


class BotConfig(AppConfig):
    """Bot application configuration."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'bot'
    verbose_name = 'Telegram Bot'

    def ready(self):
        """Import signal handlers when app is ready."""
        import bot.signals  # noqa

