import requests
import os
import phonenumbers


tap_pay_url = os.getenv("TAP_PAY_API_URL")
tap_pay_secret_key = os.getenv("TAP_PAY_SECRET_KEY")
frontend_url = os.getenv("FRONTEND_URL")
backend_url = os.getenv("BACKEND_URL")


def initiate_payment(invoice):
    phone_number = invoice.job.client.phone_number

    parsed_number = phonenumbers.parse(phone_number)
    data = {
        "amount": invoice.total_amount,
        "currency": "SAR",
        "customer": {
            "first_name": invoice.job.client.first_name,
            "last_name": invoice.job.client.last_name,
            "email": invoice.job.client.last_name,
            "phone": {
                "country_code": parsed_number.country_code,
                "number": parsed_number.national_number,
            },
        },
        "source": {"id": "src_all"},
        "redirect": {"url": "{{frontend_url}}/payment/callback}"},
        "post": {"url": f"{backend_url}/api/users/tap/webhook/"},
        "metadata": {
            "order_id": str(invoice.job.id),
            "user_id": str(invoice.job.client.id),
            "invoice_id": str(invoice.id),
        },
    }

    headers = {
        "Authorization": f"Bearer {tap_pay_secret_key}",
        "Content-Type": "application/json",
    }
    response = requests.post(tap_pay_url, json=data, headers=headers)
    if response.status_code == 200:
        payment_url = response.json().get("transaction")
        return payment_url.url
    else:
        error_message = response.json().get(
            "message", "Error occurred while processing payment"
        )
        raise Exception(f"Payment initiation failed: {error_message}")
