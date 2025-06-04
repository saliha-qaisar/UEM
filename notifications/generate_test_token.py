# generate_test_token.py
import random
import string


def generate_mock_fcm_token():
    # FCM tokens are typically 152-164 characters long
    token_length = random.randint(152, 164)
    chars = string.ascii_letters + string.digits + "_:-"
    return "".join(random.choice(chars) for _ in range(token_length))


if __name__ == "__main__":
    test_token = generate_mock_fcm_token()
    print(f"Generated test FCM token: {test_token}")
    print(f"Length: {len(test_token)} characters")
