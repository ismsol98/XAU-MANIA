"""
XAU MANIA - WhatsApp Notification (via CallMeBot API)
Free WhatsApp messaging API - no business account needed.
"""

import requests
import urllib.parse
from config import WHATSAPP_PHONE, WHATSAPP_API_KEY
from utils.logger import setup_logger

logger = setup_logger("notification.whatsapp")


def send_whatsapp_message(message: str) -> bool:
    """Send a message via CallMeBot WhatsApp API."""
    if not WHATSAPP_PHONE or not WHATSAPP_API_KEY:
        logger.debug("WhatsApp not configured, skipping")
        return False

    # Strip HTML tags for WhatsApp (plain text)
    import re
    clean = re.sub(r'<[^>]+>', '', message)

    encoded = urllib.parse.quote(clean)
    url = (
        f"https://api.callmebot.com/whatsapp.php"
        f"?phone={WHATSAPP_PHONE}"
        f"&text={encoded}"
        f"&apikey={WHATSAPP_API_KEY}"
    )

    for attempt in range(3):
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code == 200:
                logger.info("WhatsApp message sent")
                return True
            logger.warning(f"WhatsApp error (attempt {attempt+1}): {resp.status_code}")
        except requests.exceptions.RequestException as e:
            logger.error(f"WhatsApp network error (attempt {attempt+1}): {e}")

    return False
