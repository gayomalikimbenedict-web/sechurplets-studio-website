"""Start the Sechurplets Studio contact API using Waitress."""

import logging

from waitress import serve

from backend.app.wsgi import create_app
from backend.security.turnstile import TurnstileVerifier
from backend.services.inquiry_store import InquiryStore
from backend.services.contact_delivery import ContactDeliveryService
from backend.services.microsoft_mailer import MicrosoftMailer


HOST = "127.0.0.1"
PORT = 8000

WAITRESS_CONFIG = {
    "threads": 4,
    "connection_limit": 20,
    "channel_timeout": 30,
    "cleanup_interval": 30,
    "max_request_header_size": 16_384,
    "max_request_body_size": 16_384,
    "expose_tracebacks": False,
}


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    logger = logging.getLogger("sechurplets.contact.startup")

    store = InquiryStore()
    store.initialize()

    turnstile = TurnstileVerifier()

    delivery_service = ContactDeliveryService(
        mailer=MicrosoftMailer(),
        inquiry_store=store,
        dry_run=True,
    )

    application = create_app(
        store,
        turnstile,
        delivery_service=delivery_service,
    )

    logger.info("Starting contact API on %s:%s", HOST, PORT)
    logger.info("Waitress configuration: %s", WAITRESS_CONFIG)

    serve(
        application,
        host=HOST,
        port=PORT,
        **WAITRESS_CONFIG,
    )


if __name__ == "__main__":
    main()
