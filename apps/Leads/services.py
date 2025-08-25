import logging

logger = logging.getLogger(__name__)


def sync_lead_to_hubspot(lead):
    """
    HubSpot sync has been disabled.
    This function is kept for backwards compatibility but does nothing.
    """
    logger.info(f"HubSpot sync skipped for lead {lead.id} - integration disabled")
    return True 