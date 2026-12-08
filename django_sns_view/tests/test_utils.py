from unittest.mock import MagicMock, Mock, patch

from cryptography import x509
from django.test import override_settings
from requests.exceptions import HTTPError

from ..types import SubscriptionConfirmation
from ..utils import (
    REQUEST_TIMEOUT_SECONDS,
    confirm_subscription,
    get_x509_cert,
    verify_notification,
)
from .helpers import SNSBaseTest
from .test_data.notifications import SNS_SUBSCRIPTION_NOTIFICATION


def make_confirmation(subscribe_url: str) -> SubscriptionConfirmation:
    return SubscriptionConfirmation.model_validate(
        {**SNS_SUBSCRIPTION_NOTIFICATION, "SubscribeURL": subscribe_url}
    )


class VerificationTest(SNSBaseTest):
    @patch("django_sns_view.utils.requests.get")
    def test_get_x509_cert(self, mock: MagicMock) -> None:
        """Test the get_pemfile util"""
        responsemock = Mock()
        mock.return_value = responsemock
        responsemock.text = self.pemfile
        result = get_x509_cert("http://www.fakeurl.com")

        mock.assert_called_with(
            "http://www.fakeurl.com",
            timeout=REQUEST_TIMEOUT_SECONDS,
            allow_redirects=False,
        )
        self.assertIsInstance(result, x509.Certificate)

    @patch("django_sns_view.utils.requests.get")
    def test_bad_keyfile(self, mock: MagicMock) -> None:
        """Test a non-valid keyfile"""
        responsemock = Mock()
        responsemock.read.return_value = "Not A Certificate"
        mock.return_value = responsemock

        with self.assertRaises(ValueError) as context_manager:
            get_x509_cert("http://www.fakeurl.com")

        the_exception = context_manager.exception
        self.assertTrue(the_exception.args[0].startswith("Unable to load PEM file"))

    @patch("django_sns_view.utils.get_x509_cert")
    def test_verify_notification_with_subject(self, mock: MagicMock) -> None:
        """Test the verification of a valid notification with Subject"""
        mock.return_value = self.x509_cert
        result = verify_notification(self.sns_notification)
        self.assertTrue(result)

    @patch("django_sns_view.utils.get_x509_cert")
    def test_verify_notification_no_subject(self, mock: MagicMock) -> None:
        """Test the verification of a valid notification without Subject"""
        mock.return_value = self.x509_cert
        result = verify_notification(self.sns_notification_no_subject)
        self.assertTrue(result)


class ConfirmSubscriptionTest(SNSBaseTest):
    @patch("django_sns_view.utils.requests.get")
    def test_successful_confirm_subscription(self, mock: MagicMock) -> None:
        """Test a successful subscription confirmation"""
        mock_resp = Mock()
        mock_resp.raise_for_status = Mock()
        mock_resp.status_code = 200

        mock.return_value = mock_resp

        response = confirm_subscription(self.sns_confirmation)

        mock.assert_called_with(
            str(self.sns_confirmation.SubscribeURL),
            timeout=REQUEST_TIMEOUT_SECONDS,
            allow_redirects=False,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode("ascii"), "OK")

    @patch("django_sns_view.utils.requests.get")
    def test_fail_confirm_subscription(self, mock: MagicMock) -> None:
        """Test a successful subscription confirmation"""
        mock_resp = Mock()
        mock_resp.raise_for_status = Mock()
        mock_resp.raise_for_status.side_effect = HTTPError("site is down")
        mock_resp.status_code = 503
        mock.return_value = mock_resp

        self.assertRaises(HTTPError, confirm_subscription, self.sns_confirmation)
        mock.assert_called_with(
            str(self.sns_confirmation.SubscribeURL),
            timeout=REQUEST_TIMEOUT_SECONDS,
            allow_redirects=False,
        )

    @patch("django_sns_view.utils.requests.get")
    def test_bad_url(self, mock: MagicMock) -> None:
        """Test to make sure an invalid URL isn't requested"""
        hosts = (
            "anon.amazonaws.com",
            "sns-a-amazonaws.com",
            "evil.example.sns-x-amazonaws.com",
        )
        for host in hosts:
            with self.subTest(host=host):
                result = confirm_subscription(make_confirmation(f"https://{host}/"))
                self.assertEqual(result.status_code, 400)
                self.assertEqual(
                    result.content.decode("ascii"), "Improper Subscription Domain"
                )
        mock.assert_not_called()

    @patch("django_sns_view.utils.requests.get")
    def test_china_region_subscribe_host(self, mock: MagicMock) -> None:
        """Test a subscribe host in an AWS China region"""
        url = "https://sns.cn-north-1.amazonaws.com.cn/?Action=ConfirmSubscription"
        result = confirm_subscription(make_confirmation(url))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(mock.call_args.args, (url,))

    @override_settings(SNS_SUBSCRIBE_DOMAIN_REGEX=r"\.example\.com$")
    @patch("django_sns_view.utils.requests.get")
    def test_custom_subscribe_host_pattern(self, mock: MagicMock) -> None:
        """Test that a custom pattern replaces the default"""
        result = confirm_subscription(make_confirmation("https://sns.example.com/"))
        self.assertEqual(result.status_code, 200)

        result = confirm_subscription(self.sns_confirmation)
        self.assertEqual(result.status_code, 400)
        mock.assert_called_once()
