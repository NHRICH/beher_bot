"""Inline keyboard builders for Telegram bot."""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from typing import Optional


def get_payment_approval_keyboard(payment_id: int) -> InlineKeyboardMarkup:
    """Create inline keyboard for payment approval/rejection."""
    keyboard = [
        [
            InlineKeyboardButton("✅ Approve", callback_data=f"payment_approve_{payment_id}"),
            InlineKeyboardButton("❌ Reject", callback_data=f"payment_reject_{payment_id}"),
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

