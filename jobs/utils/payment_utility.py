import requests
import os

from jobs.enums.invoice_type import InvoiceType


tap_pay_url = os.getenv("TAP_PAY_API_URL")
tap_pay_api_key = os.getenv("TAP_PAY_API_KEY")
frontend_url = os.getenv("FRONTEND_URL")
backend_url = os.getenv("BACKEND_URL")


def initiate_payment(invoice):

    job = invoice.job
    phone_number = (
        job.client.phone_number if job else invoice.subscription.client.phone_number
    )
    expiry_time = (
        40
        if hasattr(invoice, "invoice_type")
        and invoice.invoice_type
        in [InvoiceType.SERVICE.value, InvoiceType.SUBSCRIPTION.value]
        else 10
    )
    if job:

        first_name = job.client.first_name
        last_name = job.client.last_name
        email = job.client.email
        client_id = job.client.id
    elif invoice.invoice_type == InvoiceType.SUBSCRIPTION.value:
        first_name = invoice.subscription.client.first_name
        last_name = invoice.subscription.client.last_name
        email = invoice.subscription.client.email
        phone_number = invoice.subscription.client.phone_number
        client_id = invoice.subscription.client.id
    order_id = (
        str(invoice.job.id)
        if invoice.invoice_type != InvoiceType.SUBSCRIPTION.value
        else str(invoice.subscription.id)
    )

    data = {
        "amount": invoice.total_amount,
        "currency": "SAR",
        "customer": {
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "phone": {
                "country_code": phone_number.country_code,
                "number": phone_number.national_number,
            },
        },
        "transaction": {"expiry": {"period": expiry_time, "type": "MINUTE"}},
        "source": {"id": "src_card"},
        "redirect": {
            "status": "SUCCESS",
            "url": f"{frontend_url}",
        },
        "post": {"url": f"{backend_url}/api/users/tap/webhook/"},
        "metadata": {
            "order_id": str(order_id),
            "user_id": str(client_id),
            "invoice_id": str(invoice.id),
        },
    }

    headers = {
        "Authorization": f"Bearer {tap_pay_api_key}",
        "Content-Type": "application/json",
    }

    response = requests.post(tap_pay_url, json=data, headers=headers)
    if response.status_code == 200:
        # print(response.json())
        payment_url = response.json().get("transaction").get("url")
        return payment_url
    else:
        error_message = response.json().get(
            "message", "Error occurred while processing payment."
        )

        raise Exception(f"Payment initiation failed: {error_message}")


def verify_payment(tap_id):
    response = requests.get(
        f"{tap_pay_url}/{tap_id}",
        headers={"Authorization": f"Bearer {tap_pay_api_key}"},
    )
    data = response.json()
    return data.get("status")
