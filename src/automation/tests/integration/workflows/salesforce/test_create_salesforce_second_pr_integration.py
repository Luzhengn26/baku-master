# Python Standard Library
import filecmp
import tempfile
from pathlib import Path
from shutil import copytree
from unittest.mock import Mock, PropertyMock, patch

# Third Party Dependencies
import yaml
from freezegun import freeze_time

# Baku Dependencies
from automation.generators.salesforce import SalesforceDataSource, SalesforcePipelineGenerator

# from automation.workflows import CreatePipelineWorkflow
from automation.workflows.perform_schema_evolution_workflow import PerformSchemaEvolutionWorkflow


@freeze_time("2024-12-31 23:59:59")  # 20241231235959
@patch.multiple(  # Patch methods related to second PR
    "automation.generators.salesforce.SalesforcePipelineGenerator",
    extract_and_overwrite_original_schedule=Mock(return_value=None),
    add_new_set_of_versioned_jobs=Mock(return_value=None),
    render_table=Mock(return_value=None),
    new_columns=PropertyMock(
        return_value=[
            "SchemaEvolutionUsername",
            "CASESAFEUserID___c",
        ]
    ),
    currently_imported_source_columns=PropertyMock(
        return_value=[
            "Id",
            "Username",
            "LastName",
            "FirstName",
            "MiddleName",
            "Suffix",
            "Name",
            "CompanyName",
            "Division",
            "Department",
            "Title",
            "Street",
            "City",
            "State",
            "PostalCode",
            "Country",
            "Latitude",
            "Longitude",
            "GeocodeAccuracy",
            "Email",
            "EmailPreferencesAutoBcc",
            "EmailPreferencesAutoBccStayInTouch",
            "EmailPreferencesStayInTouchReminder",
            "SenderEmail",
            "SenderName",
            "Signature",
            "StayInTouchSubject",
            "StayInTouchSignature",
            "StayInTouchNote",
            "Phone",
            "Fax",
            "MobilePhone",
            "Alias",
            "CommunityNickname",
            "BadgeText",
            "IsActive",
            "TimeZoneSidKey",
            "UserRoleId",
            "LocaleSidKey",
            "ReceivesInfoEmails",
            "ReceivesAdminInfoEmails",
            "EmailEncodingKey",
            "DefaultCurrencyIsoCode",
            "CurrencyIsoCode",
            "ProfileId",
            "UserType",
            "StartDay",
            "EndDay",
            "LanguageLocaleKey",
            "EmployeeNumber",
            "DelegatedApproverId",
            "ManagerId",
            "LastLoginDate",
            "LastPasswordChangeDate",
            "CreatedDate",
            "CreatedById",
            "LastModifiedDate",
            "LastModifiedById",
            "SystemModstamp",
            "PasswordExpirationDate",
            "NumberOfFailedLogins",
            "SuAccessExpirationDate",
            "OfflineTrialExpirationDate",
            "OfflinePdaTrialExpirationDate",
            "UserPermissionsMarketingUser",
            "UserPermissionsOfflineUser",
            "UserPermissionsAvantgoUser",
            "UserPermissionsCallCenterAutoLogin",
            "UserPermissionsSFContentUser",
            "UserPermissionsKnowledgeUser",
            "UserPermissionsInteractionUser",
            "UserPermissionsSupportUser",
            "UserPermissionsLiveAgentUser",
            "UserPermissionsChatterAnswersUser",
            "ForecastEnabled",
            "UserPreferencesActivityRemindersPopup",
            "UserPreferencesEventRemindersCheckboxDefault",
            "UserPreferencesTaskRemindersCheckboxDefault",
            "UserPreferencesReminderSoundOff",
            "UserPreferencesDisableAllFeedsEmail",
            "UserPreferencesDisableFollowersEmail",
            "UserPreferencesDisableProfilePostEmail",
            "UserPreferencesDisableChangeCommentEmail",
            "UserPreferencesDisableLaterCommentEmail",
            "UserPreferencesDisProfPostCommentEmail",
            "UserPreferencesApexPagesDeveloperMode",
            "UserPreferencesReceiveNoNotificationsAsApprover",
            "UserPreferencesReceiveNotificationsAsDelegatedApprover",
            "UserPreferencesHideCSNGetChatterMobileTask",
            "UserPreferencesDisableMentionsPostEmail",
            "UserPreferencesDisMentionsCommentEmail",
            "UserPreferencesHideCSNDesktopTask",
            "UserPreferencesHideChatterOnboardingSplash",
            "UserPreferencesHideSecondChatterOnboardingSplash",
            "UserPreferencesDisCommentAfterLikeEmail",
            "UserPreferencesDisableLikeEmail",
            "UserPreferencesSortFeedByComment",
            "UserPreferencesDisableMessageEmail",
            "UserPreferencesHideLegacyRetirementModal",
            "UserPreferencesDisableBookmarkEmail",
            "UserPreferencesDisableSharePostEmail",
            "UserPreferencesEnableAutoSubForFeeds",
            "UserPreferencesDisableFileShareNotificationsForApi",
            "UserPreferencesShowTitleToExternalUsers",
            "UserPreferencesShowManagerToExternalUsers",
            "UserPreferencesShowEmailToExternalUsers",
            "UserPreferencesShowWorkPhoneToExternalUsers",
            "UserPreferencesShowMobilePhoneToExternalUsers",
            "UserPreferencesShowFaxToExternalUsers",
            "UserPreferencesShowStreetAddressToExternalUsers",
            "UserPreferencesShowCityToExternalUsers",
            "UserPreferencesShowStateToExternalUsers",
            "UserPreferencesShowPostalCodeToExternalUsers",
            "UserPreferencesShowCountryToExternalUsers",
            "UserPreferencesShowProfilePicToGuestUsers",
            "UserPreferencesShowTitleToGuestUsers",
            "UserPreferencesShowCityToGuestUsers",
            "UserPreferencesShowStateToGuestUsers",
            "UserPreferencesShowPostalCodeToGuestUsers",
            "UserPreferencesShowCountryToGuestUsers",
            "UserPreferencesHideInvoicesRedirectConfirmation",
            "UserPreferencesHideStatementsRedirectConfirmation",
            "UserPreferencesHideS1BrowserUI",
            "UserPreferencesDisableEndorsementEmail",
            "UserPreferencesPathAssistantCollapsed",
            "UserPreferencesCacheDiagnostics",
            "UserPreferencesShowEmailToGuestUsers",
            "UserPreferencesShowManagerToGuestUsers",
            "UserPreferencesShowWorkPhoneToGuestUsers",
            "UserPreferencesShowMobilePhoneToGuestUsers",
            "UserPreferencesShowFaxToGuestUsers",
            "UserPreferencesShowStreetAddressToGuestUsers",
            "UserPreferencesLightningExperiencePreferred",
            "UserPreferencesPreviewLightning",
            "UserPreferencesHideEndUserOnboardingAssistantModal",
            "UserPreferencesHideLightningMigrationModal",
            "UserPreferencesHideSfxWelcomeMat",
            "UserPreferencesHideBiggerPhotoCallout",
            "UserPreferencesGlobalNavBarWTShown",
            "UserPreferencesGlobalNavGridMenuWTShown",
            "UserPreferencesCreateLEXAppsWTShown",
            "UserPreferencesFavoritesWTShown",
            "UserPreferencesRecordHomeSectionCollapseWTShown",
            "UserPreferencesRecordHomeReservedWTShown",
            "UserPreferencesFavoritesShowTopFavorites",
            "UserPreferencesExcludeMailAppAttachments",
            "UserPreferencesSuppressTaskSFXReminders",
            "UserPreferencesSuppressEventSFXReminders",
            "UserPreferencesPreviewCustomTheme",
            "UserPreferencesHasCelebrationBadge",
            "UserPreferencesUserDebugModePref",
            "UserPreferencesSRHOverrideActivities",
            "UserPreferencesNewLightningReportRunPageEnabled",
            "UserPreferencesReverseOpenActivitiesView",
            "UserPreferencesNativeEmailClient",
            "UserPreferencesHideBrowseProductRedirectConfirmation",
            "UserPreferencesHideOnlineSalesAppWelcomeMat",
            "ContactId",
            "AccountId",
            "CallCenterId",
            "Extension",
            "FederationIdentifier",
            "AboutMe",
            "FullPhotoUrl",
            "SmallPhotoUrl",
            "IsExtIndicatorVisible",
            "OutOfOfficeMessage",
            "MediumPhotoUrl",
            "DigestFrequency",
            "DefaultGroupNotificationFrequency",
            "LastViewedDate",
            "LastReferencedDate",
            "BannerPhotoUrl",
            "SmallBannerPhotoUrl",
            "MediumBannerPhotoUrl",
            "IsProfilePhotoActive",
            "IndividualId",
            "natterbox__Natterbox_Password__c",
            "natterbox__Natterbox_Username__c",
            "et4ae5__Default_ET_Page__c",
            "et4ae5__Default_MID__c",
            "et4ae5__ExactTargetForAppExchangeAdmin__c",
            "et4ae5__ExactTargetForAppExchangeUser__c",
            "et4ae5__ExactTargetUsername__c",
            "et4ae5__ExactTarget_OAuth_Token__c",
            "et4ae5__ValidExactTargetAdmin__c",
            "et4ae5__ValidExactTargetUser__c",
            "Active_for_cases__c",
            "Languages__c",
            "Number_of_Open_Cases__c",
            "Open_cases_limit__c",
            "ProfileName__c",
            "N26_RR_NoCases__c",
            "nbavs__SIP_Extension__c",
            "Teamlead__c",
            "NVMContactWorld__MostRecentCallEventTimestamp__c",
            "NVMContactWorld__MostRecentCallIsActive__c",
            "NVMContactWorld__MostRecentCall__c",
            "NVMContactWorld__NVM_Agent_Id__c",
            "NVMContactWorld__NotesCollapsed__c",
            "Power_of_One__c",
            "Market__c",
            "RBR_User__c",
            "Company__c",
            "LiveChatName__c",
            "Team__c",
            "CASESAFEUserID__c",
            "Site__c",
            "nbavs__GMT_Offset__c",
        ]
    ),
)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists", return_value=True)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource._probe_salesforce_columns")
def test_create_salesforce_second_pr_integration(
    mocked_probe_salesforce_columns,
    mocked_source_exists,
    mock_salesforce_describe_response_schema_evolution,
    salesforce_workflows_integration_tests_path,
    mock_github_repo,
    table_name="user",
    requester_email="john@doe.com",
    pipeline_owner_email="john@doe.com",
    related_jira_ticket="ABC-123",
):
    mocked_probe_salesforce_columns.return_value = mock_salesforce_describe_response_schema_evolution
    # mocked_probe_salesforce_columns.return_value = mock_salesforce_describe_response_schema_evolution
    with tempfile.TemporaryDirectory(dir=salesforce_workflows_integration_tests_path) as repo_dir:

        mock_github_repo.repo_path = Path(
            repo_dir,
        )

        # Define the SalesforcePipelineGenerator
        pipeline_generator = SalesforcePipelineGenerator(
            data_source=SalesforceDataSource(
                table_name=table_name,
            ),
            pipeline_owner_email=pipeline_owner_email,
            root_path=mock_github_repo.repo_path,
        )

        # Define the CreatePipelineWorkflow with the relevant mocked attributes
        salesforce_workflow = PerformSchemaEvolutionWorkflow(
            pipeline_generator=pipeline_generator,
            baku_repo=mock_github_repo,
            requester_email=requester_email,
            related_jira_ticket=related_jira_ticket,
        )

        pipeline_generator.create_pipeline_folder()

        fixture_folder = Path(
            salesforce_workflows_integration_tests_path,
            "fixtures",
            "test_create_salesforce_second_pr_integration",
        )

        copytree(
            str(fixture_folder),
            str(pipeline_generator.pipeline_folder_path),
            dirs_exist_ok=True,
        )

        pipeline_generator.version = "20241231235959"
        pipeline_generator._original_schedule = "0-59/15 * * * *"

        salesforce_workflow.run()

        # Check that the pipeline folder has been created
        assert salesforce_workflow.pipeline_generator.pipeline_folder_path.exists()

        # Make sure that the output pipeline yaml file is as it is expected
        expected_pipeline_yaml_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_create_salesforce_second_pr_integration",
            "salesforce-user.yaml",
        )

        with open(expected_pipeline_yaml_file_path, "r", encoding="utf-8") as f:
            expected_pipeline = yaml.safe_load(f)

        with open(salesforce_workflow.pipeline_generator.pipeline_yaml_file_path, "r", encoding="utf-8") as f:
            output_pipeline = yaml.safe_load(f)

        assert expected_pipeline == output_pipeline

        # # # Make sure that the output table ddl file is as it is expected
        expected_table_ddl_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_create_salesforce_second_pr_integration",
            "create_salesforce_user_20241231235959_table.sql.jinja2",
        )

        assert filecmp.cmp(
            expected_table_ddl_file_path,
            salesforce_workflow.pipeline_generator.table_file_path,
        )

        # Make sure that the output public view ddl file is as it is expected
        expected_table_ddl_file_path = Path(
            Path(__file__).parent,
            "expectations",
            "test_create_salesforce_second_pr_integration",
            "create_public_salesforce_user_view.sql.jinja2",
        )

        assert filecmp.cmp(
            expected_table_ddl_file_path,
            salesforce_workflow.pipeline_generator.view_file_path,
        )
