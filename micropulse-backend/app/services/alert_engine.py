import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert, AlertType
from app.config import settings


async def check_and_alert(service, heartbeat, db: AsyncSession, redis=None) -> None:
    """Check heartbeat metrics against service thresholds and create alerts."""
    now    = datetime.now(timezone.utc)
    alerts = []

    if heartbeat.cpu_percent is not None and service.cpu_threshold:
        if heartbeat.cpu_percent > service.cpu_threshold:
            alerts.append(Alert(
                id          = str(uuid.uuid4()),
                service_id  = service.id,
                alert_type  = AlertType.HIGH_CPU,
                message     = f"CPU at {heartbeat.cpu_percent:.1f}% (threshold: {service.cpu_threshold}%)",
                is_resolved = False,
                created_at  = now,
            ))

    if heartbeat.memory_percent is not None and service.memory_threshold:
        if heartbeat.memory_percent > service.memory_threshold:
            alerts.append(Alert(
                id          = str(uuid.uuid4()),
                service_id  = service.id,
                alert_type  = AlertType.HIGH_MEMORY,
                message     = f"Memory at {heartbeat.memory_percent:.1f}% (threshold: {service.memory_threshold}%)",
                is_resolved = False,
                created_at  = now,
            ))

    if heartbeat.response_time_ms is not None and service.response_time_threshold:
        if heartbeat.response_time_ms > service.response_time_threshold:
            alerts.append(Alert(
                id          = str(uuid.uuid4()),
                service_id  = service.id,
                alert_type  = AlertType.HIGH_RESPONSE_TIME,
                message     = f"Response time {heartbeat.response_time_ms:.0f}ms (threshold: {service.response_time_threshold}ms)",
                is_resolved = False,
                created_at  = now,
            ))

    # ── Always save to DB first — email is a side-effect, never blocks ──
    for alert in alerts:
        db.add(alert)

    if alerts:
        await db.commit()

        # ── Send notifications after successful DB save ──────────
        for alert in alerts:
            try:
                if service.alert_email:
                    await send_email_alert(
                        to_email     = service.alert_email,
                        subject      = f"⚠️ MicroPulse Alert: {service.name}",
                        service_name = service.name,
                        alert_type   = str(alert.alert_type),
                        message      = alert.message,
                        timestamp    = now,
                    )
            except Exception as e:
                print(f"[AlertEngine] Email notification error (alert still saved): {e}")

            try:
                if service.alert_slack_webhook:
                    await send_slack_alert(
                        webhook_url = service.alert_slack_webhook,
                        message     = f"⚠️ *{service.name}*: {alert.message}",
                    )
            except Exception as e:
                print(f"[AlertEngine] Slack notification error (alert still saved): {e}")


async def send_email_alert(
    to_email: str,
    subject: str,
    service_name: str,
    alert_type: str,
    message: str,
    timestamp: datetime,
) -> None:
    """Send a formatted HTML alert email via Gmail SMTP."""
    try:
        import aiosmtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text      import MIMEText

        if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
            print(f"[AlertEngine] Email skipped — SMTP not configured. Set SMTP_USER and SMTP_PASSWORD in .env")
            return

        # ── Determine alert colour / icon ────────────────────────
        alert_lower = alert_type.lower()
        if "cpu" in alert_lower:
            colour = "#ef4444"
            icon   = "🔥"
            label  = "High CPU Usage"
        elif "memory" in alert_lower:
            colour = "#f97316"
            icon   = "💾"
            label  = "High Memory Usage"
        elif "response" in alert_lower:
            colour = "#eab308"
            icon   = "⏱️"
            label  = "Slow Response Time"
        elif "down" in alert_lower:
            colour = "#dc2626"
            icon   = "🔴"
            label  = "Service Offline"
        elif "chaos" in alert_lower:
            colour = "#8b5cf6"
            icon   = "⚡"
            label  = "Chaos Attack"
        else:
            colour = "#3b82f6"
            icon   = "⚠️"
            label  = "Alert"

        ts_str = timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")

        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#0f172a;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#0f172a;padding:32px 0;">
    <tr><td align="center">
      <table width="560" cellpadding="0" cellspacing="0"
             style="background:#1e293b;border-radius:12px;overflow:hidden;border:1px solid #334155;">

        <!-- Header -->
        <tr>
          <td style="background:{colour};padding:20px 32px;">
            <table cellpadding="0" cellspacing="0">
              <tr>
                <td style="font-size:28px;padding-right:12px;">{icon}</td>
                <td>
                  <div style="color:#fff;font-size:18px;font-weight:700;letter-spacing:0.5px;">
                    MicroPulse Alert
                  </div>
                  <div style="color:rgba(255,255,255,0.85);font-size:13px;margin-top:2px;">
                    {label}
                  </div>
                </td>
              </tr>
            </table>
          </td>
        </tr>

        <!-- Body -->
        <tr>
          <td style="padding:28px 32px;">

            <!-- Service name -->
            <div style="margin-bottom:20px;">
              <div style="color:#94a3b8;font-size:11px;text-transform:uppercase;
                          letter-spacing:1px;margin-bottom:4px;">Service</div>
              <div style="color:#f1f5f9;font-size:20px;font-weight:700;">{service_name}</div>
            </div>

            <!-- Alert message box -->
            <div style="background:#0f172a;border-left:4px solid {colour};
                        border-radius:0 8px 8px 0;padding:14px 18px;margin-bottom:20px;">
              <div style="color:#94a3b8;font-size:11px;text-transform:uppercase;
                          letter-spacing:1px;margin-bottom:6px;">Details</div>
              <div style="color:#f1f5f9;font-size:14px;line-height:1.6;">{message}</div>
            </div>

            <!-- Timestamp -->
            <div style="color:#475569;font-size:12px;border-top:1px solid #334155;
                        padding-top:16px;margin-top:8px;">
              🕐 Triggered at {ts_str}
            </div>

          </td>
        </tr>

        <!-- Footer -->
        <tr>
          <td style="background:#0f172a;padding:16px 32px;border-top:1px solid #1e293b;">
            <div style="color:#475569;font-size:11px;text-align:center;">
              Sent by MicroPulse Monitoring · You are receiving this because an alert
              email is configured for <strong style="color:#64748b;">{service_name}</strong>
            </div>
          </td>
        </tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""

        plain_body = f"MicroPulse Alert — {service_name}\n\n{label}\n\n{message}\n\nTriggered: {ts_str}"

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = f"MicroPulse <{settings.SMTP_USER}>"
        msg["To"]      = to_email

        msg.attach(MIMEText(plain_body, "plain"))
        msg.attach(MIMEText(html_body,  "html"))

        await aiosmtplib.send(
            msg,
            hostname  = settings.SMTP_HOST,
            port      = settings.SMTP_PORT,
            username  = settings.SMTP_USER,
            password  = settings.SMTP_PASSWORD,
            start_tls = True,
        )
        print(f"[AlertEngine] ✉️  Email sent → {to_email} | {subject}")

    except Exception as e:
        print(f"[AlertEngine] Email failed: {e}")
        raise  # Let caller handle / log — alert is already in DB


async def send_slack_alert(webhook_url: str, message: str) -> None:
    try:
        import httpx
        async with httpx.AsyncClient() as client:
            await client.post(
                webhook_url,
                json    = {"text": message},
                timeout = 10,
            )
        print(f"[AlertEngine] Slack alert sent")
    except Exception as e:
        print(f"[AlertEngine] Slack failed: {e}")
        raise
