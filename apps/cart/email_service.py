"""
email_service.py — Production-ready version để gửi email xác nhận đơn hàng.
- Gửi trực tiếp tới email khách hàng (order.email).
- Chạy background thread để không block request.
- Log đầy đủ kết quả và lỗi.
"""
from __future__ import annotations
import logging
import threading
import resend
from django.template.loader import render_to_string
from django.conf import settings
from django.urls import reverse

logger = logging.getLogger(__name__)


def _send_email(order, order_detail_url: str) -> None:
    """
    Gửi email xác nhận order trong background thread.
    Luôn gửi tới email khách hàng (order.email)
    """
    recipient = order.email
    if not recipient:
        logger.warning(f"[email] Order {order.code}: no recipient — skip sending.")
        return

    if not getattr(settings, "RESEND_API_KEY", ""):
        logger.warning(f"[email] RESEND_API_KEY not configured — skip for order {order.code}.")
        return

    try:
        resend.api_key = settings.RESEND_API_KEY

        # Render HTML template
        html_content = render_to_string(
            "emails/order_confirmation.html",
            {
                "order": order,
                "order_detail_url": order_detail_url,
            },
        )

        subject = f"[Dat Shoes] Xác nhận đơn hàng #{order.code} - Thanh toán thành công"
        text_content = (
            f"Xác nhận đơn hàng #{order.code}\n"
            f"Xin chào {order.full_name}\n"
            f"Đơn hàng đã được thanh toán.\n"
            f"Tổng tiền: {int(order.total_amount):,}₫\n"
            f"Phương thức: {order.get_payment_method_display()}\n"
            f"Chi tiết: {order_detail_url}\n"
            f"Cảm ơn bạn đã mua sắm tại Dat Shoes!"
        )

        params = {
            "from": settings.DEFAULT_FROM_EMAIL,
            "to": [recipient],
            "subject": subject,
            "html": html_content,
            "text": text_content,
        }

        result = resend.Emails.send(params)
        logger.info(f"[email] Sent to {recipient} for order {order.code} — id: {result.get('id')}")

    except Exception as exc:
        logger.error(f"[email] Failed to send for order {order.code}: {exc}")


def send_order_confirmation(order, request=None) -> None:
    """
    Gửi email xác nhận đơn hàng cho khách hàng.
    - request: dùng để build absolute URL nếu có.
    - Thread background để không block request.
    """
    # Build absolute URL
    if request:
        try:
            order_detail_url = request.build_absolute_uri(
                reverse("cart:order_detail", kwargs={"code": order.code})
            )
        except Exception:
            order_detail_url = _build_url(order)
    else:
        order_detail_url = _build_url(order)

    # Gửi email trong thread
    t = threading.Thread(
        target=_send_email,
        args=(order, order_detail_url),
        daemon=True,
    )
    t.start()


def _build_url(order) -> str:
    """
    Fallback URL chi tiết order khi không có request.
    Ví dụ: http://localhost:8000/cart/orders/OD2E78EAEB6131/
    """
    base_url = getattr(settings, "SITE_URL", "http://localhost:8000").rstrip("/")
    return f"{base_url}/cart/orders/{order.code}/"