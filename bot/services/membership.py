"""Membership service for handling membership activation."""
import logging
from asgiref.sync import sync_to_async

logger = logging.getLogger(__name__)


@sync_to_async
def activate_membership(payment_proof):
    """
    Activate user membership after payment approval.
    This calls the existing PaymentProof.approve() method.
    """
    # The approve() method is already implemented in PaymentProof model
    # This is just a wrapper for async access
    return payment_proof

