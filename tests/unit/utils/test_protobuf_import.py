# Third Party Dependencies
from google.protobuf.timestamp_pb2 import Timestamp
from n26.proto.app.openbanking.v1.open_banking_request_pb2 import OpenBankingRequest
from n26.proto.app.oxygenium.v1.customer_login_attempt_pb2 import CustomerLoginAttempt
from n26.proto.app.technetium.v1.open_banking_request_pb2 import OpenBankingRequest as Obr


def test_login_attempts_import():
    # test that changing to different commit gets us the new protobuf
    m2 = CustomerLoginAttempt()
    m2.process = "LOGIN_WITH_PASSWORD"
    m2.hashed_mfa_token.value = "abcd"
    the_time = Timestamp()
    the_time.GetCurrentTime()
    m2.time.seconds = the_time.seconds
    m2.time.nanos = the_time.nanos
    m2.user_agent = "my_computer"
    m2.client_id = "the client"
    m2.user_ip = "some strings"
    m2.user_id.value = "my_user_id"
    m2.plain_email.value = "me@email.com"
    m2.tpp_name.value = "what is tpp??"
    m2.result = "fantastic"
    m2.result_failure_cause.value = "okay why a different type"


def test_open_banking_proto_import():
    open_banking_request = OpenBankingRequest()
    open_banking_request.interface = "the_interface"
    open_banking_request.account_information.account_id = "001122"


def test_technetium_open_banking_proto_import():
    technetium_open_banking_request = Obr()
    technetium_open_banking_request.interface = "the_interface"
    technetium_open_banking_request.user_id = "001122"
    technetium_open_banking_request.request_id = "333444555"
    technetium_open_banking_request.status_code = 200
