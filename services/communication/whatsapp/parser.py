"""
WhatsApp Payload Parser (Layer 3)
Extracts sender info and text messages from incoming WhatsApp Business webhook JSON payload.
"""
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class WhatsAppParser:
    @staticmethod
    def parse_incoming_message(payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Parses WhatsApp webhook payload.
        Returns: { 'sender_id': str, 'message_text': str } or None if not a text message.
        """
        try:
            entry = payload.get("entry", [])[0]
            changes = entry.get("changes", [])[0]
            value = changes.get("value", {})
            messages = value.get("messages", [])

            if not messages:
                return None

            message = messages[0]
            msg_type = message.get("type")

            # Extract phone number
            contact = value.get("contacts", [])[0]
            sender_id = contact.get("wa_id") or message.get("from")

            if msg_type == "text":
                text_content = message.get("text", {}).get("body", "")
                return {
                    "sender_id": sender_id,
                    "message_text": text_content,
                    "name": contact.get("profile", {}).get("name", "WhatsApp User"),
                }
            else:
                logger.warning(f"[WhatsAppParser] Unsupported message type: {msg_type}")
                return {
                    "sender_id": sender_id,
                    "message_text": f"[Unsupported media: {msg_type}]",
                    "name": contact.get("profile", {}).get("name", "WhatsApp User"),
                }

        except (IndexError, KeyError, TypeError) as e:
            logger.error(f"[WhatsAppParser] Failed parsing webhook payload: {e}")
            return None
