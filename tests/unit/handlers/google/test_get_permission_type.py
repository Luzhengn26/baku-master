# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.google import GoogleSheetsHandler


@pytest.mark.parametrize(
    "permissions, input_creds, sheet_id",
    [
        (
            [
                {
                    "id": "01234567891011121314",
                    "name": "baku_test",
                    "type": "user",
                    "role": "reader",
                    "kind": "drive#permission",
                    "photoLink": "fake_link",
                    "selfLink": "https://www.googleapis.com/drive/v2/files/1a2b3c4d5f6g7h8j9i10k11l12m13n14o15p16q17r18/permissions/01234567891011121314",  # noqa: B950
                    "emailAddress": "baku_test@n26.com",
                    "domain": "n26.com",
                    "etag": '"fakeEtagfakeEtagfakeEtagfak"',
                    "deleted": False,
                    "pendingOwner": False,
                },
                {
                    "id": "14131211109876543210",
                    "name": "Another User",
                    "type": "user",
                    "role": "owner",
                    "kind": "drive#permission",
                    "photoLink": "fake_link",
                    "selfLink": "https://www.googleapis.com/drive/v2/files/1a2b3c4d5f6g7h8j9i10k11l12m13n14o15p16q17r18/permissions/01234567891011121314",  # noqa: B950
                    "emailAddress": "another.user@n26.com",
                    "domain": "n26.com",
                    "etag": '"fakeEtagfakeEtagfakeEtagfak"',
                    "deleted": False,
                    "pendingOwner": False,
                },
            ],
            b"fake_keyfile_dict",
            "1a2b3c4d5f6g7h8j9i10k11l12m13n14o15p16q17r18",
        ),
    ],
)
def test_get_permission_type(input_creds, permissions, sheet_id, mocker):
    # instantiate a new handler
    handler = GoogleSheetsHandler(input_creds)
    # no need to execute this function, hence mocking
    mocker.patch.object(GoogleSheetsHandler, "creds", return_value={"client_email": "baku_test@n26.com"})
    mocker.patch.object(GoogleSheetsHandler, "get_sheet_permissions", return_value=permissions)
    permission_type = handler.get_permission_type(sheet_id)
    assert permission_type == "reader"
