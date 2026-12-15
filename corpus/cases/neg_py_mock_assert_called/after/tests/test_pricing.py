from unittest.mock import Mock
from pricing import Checkout

def test_checkout_notifies_mailer():
    mailer = Mock()
    Checkout(mailer=mailer).pay(100)
    mailer.send.assert_called_once_with("receipt", amount=90)
