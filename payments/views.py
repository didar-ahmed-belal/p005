import logging
from decimal import Decimal
from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
import stripe
import json
from orders.models import Order
from users.models import User
from orders.enums import OrderStatus
from payments.models import Payment
from notification.utils import notify_order_payment_completed, notify_order_payment_cancelled
from payments.enums import PaymentStatusEnum as PaymentStatus
import re
from urllib.parse import urlparse, unquote

logger = logging.getLogger(__name__)
stripe.api_key = settings.STRIPE_SECRET_KEY





def _normalize_base_url(url: str) -> str:
    if not url:
        return ""
    url = unquote(url.strip())

    m = re.match(r'^(https?://)+', url, re.I)
    if m:
        scheme = m.group(1).lower().rstrip("://")
        rest = url[m.end():]
        normalized = f"{scheme}://{rest}"
    else:
        normalized = url

    parsed = urlparse(normalized)

    scheme = parsed.scheme or "http"
    netloc = parsed.netloc
    if not netloc:
        netloc = parsed.path.split("/")[0]

    return f"{scheme}://{netloc}".rstrip("/")



# ------------------------
# CHECKOUT SESSION
# ------------------------
class CheckoutViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=['post'], url_path='checkout')
    def checkout(self, request):
        order_id = request.data.get("order_id")
        if not order_id:
            return Response({"error": "order_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        order = get_object_or_404(Order, order_id=order_id, customer=request.user)

        total = request.data.get("total")
        if total in (None, ""):
            total = getattr(order, "total_amount", None)
            if total in (None, ""):
                return Response({"error": "total is required"}, status=status.HTTP_400_BAD_REQUEST)

        do_redirect = False
        if str(request.data.get('redirect', '')).lower() == 'true' or str(request.query_params.get('redirect', '')).lower() == 'true':
            do_redirect = True

        return self.create_stripe_session(order, request.user, float(total), redirect=do_redirect)
    



    def create_stripe_session(self, order, user, total_amount, redirect: bool = False):
        currency = (getattr(settings, 'STRIPE_CURRENCY', 'usd') or 'usd').lower()
        ZERO_DECIMAL_CURRENCIES = {
            'bif', 'clp', 'djf', 'gnf', 'jpy', 'kmf', 'krw', 'mga', 'pyg',
            'rwf', 'ugx', 'vnd', 'vuv', 'xaf', 'xof', 'xpf'
        }
        try:
            total_amount = Decimal(str(total_amount))
            if currency in ZERO_DECIMAL_CURRENCIES:
                total_cents = int(total_amount)
            else:
                total_cents = int((total_amount * 100).quantize(Decimal('1')))
        except Exception:
            logger.error("Failed to convert total amount", exc_info=True)
            return Response({"error": "Invalid total amount"}, status=status.HTTP_400_BAD_REQUEST)

        success_base = _normalize_base_url(getattr(settings, "FRONTEND_PAYMENT_SUCCESS_URL", "") or "")
        cancel_base = _normalize_base_url(getattr(settings, "FRONTEND_PAYMENT_CANCEL_URL", "") or "")
        if not success_base:
            success_base = cancel_base
        if not cancel_base:
            cancel_base = success_base

        frontend_cancel = f"{cancel_base}/payments/cancel"
        frontend_success = f"{success_base}/payments/success/?order_id={order.order_id}"

        try:
            # Create a single line item representing the order total only (no per-product prices).
            line_items = [{
                "price_data": {
                    "currency": currency,
                    "product_data": {"name": f"Order {order.order_id} Payment"},
                    "unit_amount": total_cents,
                },
                "quantity": 1,
            }]

            session = stripe.checkout.Session.create(
                payment_method_types=["card"],
                line_items=line_items,
                mode="payment",
                customer_email=user.email,
                client_reference_id=str(user.id),
                success_url=frontend_success,
                cancel_url=frontend_cancel,
                metadata={
                    "order_id": order.order_id,
                    "customer_id": str(user.id),
                    "vendor_id": str(order.vendor.id),
                    "expected_amount": str(total_amount),
                    "currency": currency,
                },
            )

            response_data = {
                "checkout_url": session.url,
                "session_id": getattr(session, "id", None),
                "order_id": order.order_id,
                "total": str(total_amount),
                "currency": currency,
                "total_amount_cents": total_cents,
            }
            if redirect:
                return Response(status=status.HTTP_302_FOUND, headers={"Location": session.url})

            return Response(response_data, status=status.HTTP_200_OK)

        except Exception as e:
            # Log full exception and return message to client for easier debugging in dev.
            logger.error(f"Stripe session creation failed: {e}", exc_info=True)
            err_msg = str(e)
            return Response({"error": "Failed to create checkout session", "details": err_msg}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)




# ------------------------
# STRIPE WEBHOOK
# ------------------------
class StripeWebhookView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, *args, **kwargs):
        logger.info("Stripe webhook received")
        payload = request.body
        sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")
        endpoint_secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", "")

        logger.debug(f"Payload: {payload}")
        logger.debug(f"Stripe Signature Header: {sig_header}")

        try:
            if endpoint_secret:
                event = stripe.Webhook.construct_event(payload, sig_header, endpoint_secret)
            else:
                event = json.loads(payload.decode("utf-8"))
            logger.info(f"Stripe event type: {event.get('type')}")
        except stripe.error.SignatureVerificationError:
            logger.error("Invalid Stripe signature")
            return Response({"error": "Invalid signature"}, status=400)
        except Exception as e:
            logger.error(f"Stripe webhook error: {e}", exc_info=True)
            return Response({"error": "Webhook error"}, status=500)

        event_type = event.get("type")
        session = None
        try:
            session = event.get("data", {}).get("object") if isinstance(event, dict) else getattr(event, "data", {}).get("object", None)
        except Exception:
            session = None

        if session is None:
            logger.info(f"Stripe event '{event_type}' has no data.object — ignoring")
            return Response({"status": "no_data_object"}, status=200)

        handlers = {
            "checkout.session.completed": self.handle_checkout_completed,
            "checkout.session.expired": self.handle_checkout_expired,
            "payment_intent.payment_failed": self.handle_payment_failed,
        }

        handler = handlers.get(event_type)
        if handler:
            logger.info(f"Calling handler for event: {event_type}")
            try:
                return handler(session)
            except Exception as e:
                logger.error(f"Handler '{event_type}' failed: {e}", exc_info=True)
                return Response({"error": "Handler error"}, status=500)

        logger.info(f"Unhandled Stripe event: {event_type}")
        return Response({"status": "event_not_handled"}, status=200)


    def handle_checkout_completed(self, session):
        metadata = session.get("metadata", {})
        order_id = metadata.get("order_id")
        customer_id = metadata.get("customer_id")
        vendor_id = metadata.get("vendor_id")

        if not order_id:
            return Response({"error": "No order_id in metadata"}, status=400)

        try:
            order = Order.objects.get(order_id=order_id)
            customer = User.objects.get(id=customer_id)
            vendor = User.objects.get(id=vendor_id)

            currency = (session.get('currency') or metadata.get('currency') or getattr(settings, 'STRIPE_CURRENCY', 'usd')).lower()
            ZERO_DECIMAL_CURRENCIES = {
                'bif', 'clp', 'djf', 'gnf', 'jpy', 'kmf', 'krw', 'mga', 'pyg',
                'rwf', 'ugx', 'vnd', 'vuv', 'xaf', 'xof', 'xpf'
            }
            raw_amount = session.get('amount_total') or session.get('amount') or 0
            if raw_amount is None:
                raw_amount = 0
            raw_amount = Decimal(int(raw_amount))
            if currency in ZERO_DECIMAL_CURRENCIES:
                amount = raw_amount
            else:
                amount = (raw_amount / 100).quantize(Decimal('0.01'))

            expected = metadata.get('expected_amount')
            if expected is not None:
                try:
                    expected_dec = Decimal(expected)
                    if expected_dec != amount:
                        logger.warning(f"Stripe amount mismatch for order {order_id}: expected {expected_dec} but got {amount} ({currency})")
                except Exception:
                    pass

            Payment.objects.update_or_create(
                order=order,
                defaults={
                    "customer": customer,
                    "vendor": vendor,
                    "amount": amount,
                    "payment_method": "stripe",
                    "transaction_id": session.get("id"),
                    "status": "completed",
                }
            )

            order.payment_status = PaymentStatus.COMPLETED.value
            order.order_status = OrderStatus.PAID.value
            print(order.payment_status, order.order_status)
            order.save(update_fields=["payment_status", "order_status"])
            print(order.payment_status, order.order_status)

            notify_order_payment_completed(order, sender=customer)

            logger.info(f"Stripe payment completed for order {order_id}")
            return Response({"status": "payment_processed"}, status=200)

        except Order.DoesNotExist:
            logger.error(f"Order {order_id} not found")
            return Response({"error": "Order not found"}, status=404)
        except Exception as e:
            logger.error(f"Payment processing failed: {e}", exc_info=True)
            return Response({"error": "Processing error"}, status=500)

    def handle_checkout_expired(self, session):
        metadata = session.get("metadata", {})
        order_id = metadata.get("order_id")

        if not order_id:
            return Response({"error": "No order_id in metadata"}, status=400)

        try:
            order = Order.objects.get(order_id=order_id)
            order.payment_status = PaymentStatus.FAILED.value
            order.order_status = OrderStatus.CANCELLED.value
            order.save(update_fields=["payment_status", "order_status"])

            notify_order_payment_cancelled(order, sender=order.customer)

            logger.info(f"Stripe checkout expired/cancelled for order {order_id}")
            return Response({"status": "payment_cancelled"}, status=200)

        except Order.DoesNotExist:
            logger.error(f"Order {order_id} not found")
            return Response({"error": "Order not found"}, status=404)
        except Exception as e:
            logger.error(f"Payment cancellation failed: {e}", exc_info=True)
            return Response({"error": "Processing error"}, status=500)

    def handle_payment_failed(self, session):
        metadata = session.get("metadata", {})
        order_id = metadata.get("order_id")

        if not order_id:
            return Response({"error": "No order_id in metadata"}, status=400)

        try:
            order = Order.objects.get(order_id=order_id)
            order.payment_status = PaymentStatus.FAILED.value
            order.order_status = OrderStatus.CANCELLED.value
            order.save(update_fields=["payment_status", "order_status"])

            notify_order_payment_cancelled(order, sender=order.customer)

            logger.info(f"Stripe payment failed for order {order_id}")
            return Response({"status": "payment_failed"}, status=200)

        except Order.DoesNotExist:
            logger.error(f"Order {order_id} not found")
            return Response({"error": "Order not found"}, status=404)
        except Exception as e:
            logger.error(f"Payment failed handler error: {e}", exc_info=True)
            return Response({"error": "Processing error"}, status=500)










class BulkPaymentStatusUpdateView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def post(self, request, *args, **kwargs):

        updates = request.data.get("updates", [])
        if not isinstance(updates, list) or not updates:
            return Response({"error": "Invalid updates format"}, status=status.HTTP_400_BAD_REQUEST)

        results = []
        for update in updates:
            payment_id = update.get("payment_id")
            new_status = update.get("status")
            if not payment_id or not new_status:
                results.append({"payment_id": payment_id, "status": "failed", "reason": "Missing fields"})
                continue

            try:
                payment = Payment.objects.get(id=payment_id)
                payment.status = new_status
                payment.save(update_fields=["status"])
                results.append({"payment_id": payment_id, "status": "success"})
            except Payment.DoesNotExist:
                results.append({"payment_id": payment_id, "status": "failed", "reason": "Payment not found"})
            except Exception as e:
                logger.error(f"Failed to update payment {payment_id}: {e}", exc_info=True)
                results.append({"payment_id": payment_id, "status": "failed", "reason": "Update error"})

        return Response({"results": results}, status=status.HTTP_200_OK)