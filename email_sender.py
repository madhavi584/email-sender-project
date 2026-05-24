import logging
import os
import smtplib
import time
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from typing import Callable, Dict, List, Optional

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
MIN_INTERVAL_SECONDS = 5


class EmailSender:
    def __init__(self, logger: logging.Logger):
        self.logger = logger

    def _build_message(
        self,
        sender_name: str,
        sender_email: str,
        recipient_email: str,
        subject: str,
        body: str,
        attachment_path: Optional[str] = None,
    ) -> MIMEMultipart:
        message = MIMEMultipart()
        message["From"] = formataddr((sender_name.strip() or sender_email, sender_email))
        message["To"] = recipient_email
        message["Subject"] = subject
        message.attach(MIMEText(body, "plain", "utf-8"))

        if attachment_path:
            with open(attachment_path, "rb") as attachment_file:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(attachment_file.read())
                encoders.encode_base64(part)

            filename = os.path.basename(attachment_path)
            part.add_header("Content-Disposition", f'attachment; filename="{filename}"')
            message.attach(part)

        return message

    def send_bulk_emails(
        self,
        sender_name: str,
        sender_email: str,
        app_password: str,
        recipients: List[str],
        subject: str,
        body: str,
        attachment_path: Optional[str],
        interval_seconds: int,
        progress_callback: Optional[Callable[[int, int, str, str], None]] = None,
    ) -> Dict[str, object]:
        total = len(recipients)
        success_count = 0
        sent = []
        failed = []
        effective_interval = max(interval_seconds, MIN_INTERVAL_SECONDS)

        try:
            with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=30) as server:
                server.starttls()
                server.login(sender_email, app_password)

                for idx, recipient in enumerate(recipients, start=1):
                    try:
                        msg = self._build_message(
                            sender_name=sender_name,
                            sender_email=sender_email,
                            recipient_email=recipient,
                            subject=subject,
                            body=body,
                            attachment_path=attachment_path,
                        )
                        server.sendmail(sender_email, recipient, msg.as_string())
                        success_count += 1
                        sent.append(recipient)
                        self.logger.info(
                            "recipient=%s | status=SUCCESS | error=",
                            recipient,
                        )
                        if progress_callback:
                            progress_callback(idx, total, recipient, "SUCCESS")
                    except Exception as ex:
                        error_message = str(ex)
                        failed.append({"recipient": recipient, "error": error_message})
                        self.logger.error(
                            "recipient=%s | status=FAILED | error=%s",
                            recipient,
                            error_message,
                        )
                        if progress_callback:
                            progress_callback(idx, total, recipient, "FAILED")

                    if idx < total:
                        time.sleep(effective_interval)
        except smtplib.SMTPAuthenticationError as ex:
            processed_count = success_count + len(failed)
            remaining = recipients[processed_count:]
            for recipient in remaining:
                failed.append(
                    {
                        "recipient": recipient,
                        "error": "Not attempted due to SMTP authentication failure.",
                    }
                )
                self.logger.error(
                    "recipient=%s | status=FAILED | error=%s",
                    recipient,
                    "Not attempted due to SMTP authentication failure.",
                )
            return {
                "success": False,
                "error": "SMTP authentication failed. Verify sender email and Gmail app password.",
                "exception": str(ex),
                "success_count": success_count,
                "sent": sent,
                "failed": failed,
                "total": total,
            }
        except (smtplib.SMTPException, OSError) as ex:
            processed_count = success_count + len(failed)
            remaining = recipients[processed_count:]
            for recipient in remaining:
                failed.append(
                    {
                        "recipient": recipient,
                        "error": "Not attempted due to SMTP/network error.",
                    }
                )
                self.logger.error(
                    "recipient=%s | status=FAILED | error=%s",
                    recipient,
                    "Not attempted due to SMTP/network error.",
                )
            return {
                "success": False,
                "error": "Unable to connect to SMTP server. Check internet connectivity and SMTP access.",
                "exception": str(ex),
                "success_count": success_count,
                "sent": sent,
                "failed": failed,
                "total": total,
            }

        return {
            "success": True,
            "error": "",
            "exception": "",
            "success_count": success_count,
            "sent": sent,
            "failed": failed,
            "total": total,
            "effective_interval": effective_interval,
        }
