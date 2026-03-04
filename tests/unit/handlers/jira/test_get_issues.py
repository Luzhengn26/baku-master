# Baku Dependencies
from baku.handlers.jira import JiraHandler


def test_get_issues_call(input_creds, projects, extract_fields, valid_updates, current_page, page_size, mocker):
    # instantiate a new handler
    handler = JiraHandler(**input_creds)
    # no need to execute this function, hence mocking
    handler.get_issues = mocker.MagicMock()
    handler.fetch_issue_details(projects, extract_fields, valid_updates, current_page, page_size)
    handler.get_issues.assert_called_once_with(projects=projects, current_page=current_page, page_size=page_size)
