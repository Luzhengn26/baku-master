# Third Party Dependencies
import pytest
import yaml

# Baku Dependencies
from scripts.iam_automation.yaml_modifier import add_user_to_groups, user_exists


class TestUserExists:
    def test_returns_true_when_user_in_any_group(self, minimal_yaml_content):
        groups = yaml.safe_load(minimal_yaml_content)["jobs"]["manage-redshift-user-groups"]["params"]["groups-users"]

        assert user_exists(groups, "existing_user_reader") is True

    def test_returns_false_when_user_absent(self, minimal_yaml_content):
        groups = yaml.safe_load(minimal_yaml_content)["jobs"]["manage-redshift-user-groups"]["params"]["groups-users"]

        assert user_exists(groups, "nonexistent_user") is False


class TestAddUserToGroups:
    def test_add_user_to_single_group(self, tmp_yaml_file):
        modified = add_user_to_groups(tmp_yaml_file, "new_user_reader", ["n26_users"])

        assert modified == ["n26_users"]
        data = yaml.safe_load(tmp_yaml_file.read_text())
        groups = data["jobs"]["manage-redshift-user-groups"]["params"]["groups-users"]
        assert "new_user_reader" in groups["n26_users"]

    def test_add_user_to_multiple_groups(self, tmp_yaml_file):
        modified = add_user_to_groups(tmp_yaml_file, "new_user_reader", ["n26_users", "credit_risk"])

        assert modified == ["n26_users", "credit_risk"]
        data = yaml.safe_load(tmp_yaml_file.read_text())
        groups = data["jobs"]["manage-redshift-user-groups"]["params"]["groups-users"]
        assert "new_user_reader" in groups["n26_users"]
        assert "new_user_reader" in groups["credit_risk"]

    def test_existing_user_can_add_group_without_base(self, tmp_yaml_file):
        modified = add_user_to_groups(tmp_yaml_file, "existing_user_reader", ["credit_risk"])

        assert modified == ["credit_risk"]
        data = yaml.safe_load(tmp_yaml_file.read_text())
        groups = data["jobs"]["manage-redshift-user-groups"]["params"]["groups-users"]
        assert "existing_user_reader" in groups["credit_risk"]

    def test_new_user_without_base_group_raises(self, tmp_yaml_file):
        with pytest.raises(ValueError, match="must be added to 'n26_users'"):
            add_user_to_groups(tmp_yaml_file, "brand_new_reader", ["credit_risk"])

    def test_skip_user_already_in_group_with_warning(self, tmp_yaml_file, capsys):
        modified = add_user_to_groups(tmp_yaml_file, "existing_user_reader", ["n26_users", "credit_risk"])

        assert modified == ["credit_risk"]
        captured = capsys.readouterr()
        assert "WARNING" in captured.out
        assert "already in n26_users" in captured.out

    def test_nonexistent_group_raises(self, tmp_yaml_file):
        with pytest.raises(ValueError, match="Group 'nonexistent_group' not found"):
            add_user_to_groups(tmp_yaml_file, "new_user_reader", ["nonexistent_group"])

    def test_file_written_is_valid_yaml(self, tmp_yaml_file):
        add_user_to_groups(tmp_yaml_file, "new_user_reader", ["n26_users"])

        data = yaml.safe_load(tmp_yaml_file.read_text())
        groups = data["jobs"]["manage-redshift-user-groups"]["params"]["groups-users"]
        assert "new_user_reader" in groups["n26_users"]
        assert "existing_user_reader" in groups["n26_users"]
        assert "rdsdb" in groups["n26_users"]

    def test_group_members_sorted_after_add(self, tmp_yaml_file):
        add_user_to_groups(tmp_yaml_file, "aaa_user_reader", ["n26_users"])

        data = yaml.safe_load(tmp_yaml_file.read_text())
        members = data["jobs"]["manage-redshift-user-groups"]["params"]["groups-users"]["n26_users"]
        assert members == sorted(members)
