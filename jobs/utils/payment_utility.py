import requests
import os


tap_pay_url = os.getenv("TAP_PAY_API_URL")
tap_pay_api_key = os.getenv("TAP_PAY_API_KEY")
frontend_url = os.getenv("FRONTEND_URL")
backend_url = os.getenv("BACKEND_URL")


def initiate_payment(invoice):
    job = invoice.job
    phone_number = job.client.phone_number
    expiry_time = (
        40
        if hasattr(invoice, "invoice_type") and invoice.invoice_type == "Service"
        else 10
    )

    data = {
        "amount": invoice.total_amount,
        "currency": "SAR",
        "customer": {
            "first_name": job.client.first_name,
            "last_name": job.client.last_name,
            "email": job.client.last_name,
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
            "order_id": str(invoice.job.id),
            "user_id": str(invoice.job.client.id),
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
