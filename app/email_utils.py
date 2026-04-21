import logging
from email.message import EmailMessage
import smtplib

from app.config import EMAIL_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USERNAME, SMTP_USE_TLS

logger = logging.getLogger(__name__)


def smtp_is_configured() -> bool:
    return bool(SMTP_HOST and EMAIL_FROM)


def send_email(to_email: str, subject: str, body: str) -> None:
    if not smtp_is_configured():
        logger.warning(
            "SMTP is not configured; skipping email send. host=%r from=%r",
            SMTP_HOST,
            EMAIL_FROM,
        )
        raise RuntimeError("SMTP is not configured")

    message = EmailMessage()
    message["From"] = EMAIL_FROM
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    logger.info("Sending email to=%s subject=%r via host=%s port=%s tls=%s", to_email, subject, SMTP_HOST, SMTP_PORT, SMTP_USE_TLS)

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as server:
        server.ehlo()
        if SMTP_USE_TLS:
            logger.debug("Starting TLS for SMTP connection")
            server.starttls()
            server.ehlo()
        if SMTP_USERNAME:
            logger.debug("Logging in to SMTP as %s", SMTP_USERNAME)
            server.login(SMTP_USERNAME, SMTP_PASSWORD)
        response = server.send_message(message)

    logger.info("Email sent successfully to=%s response=%s", to_email, response)
