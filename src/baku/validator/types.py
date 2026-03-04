"""
This abstraction is a bit messy for now, due to specific implementations of the jsonschema library
"""

# Python Standard Library
import re
from collections.abc import Generator
from typing import Any

# Third Party Dependencies
from jsonschema import FormatChecker
from jsonschema.validators import extend

BASE_FORMAT_CHECKER = FormatChecker


class CronValidator:
    """Custom cron validator class."""

    def _check_minute(self, minute):
        """Check if cron minute is valid or not."""
        min_regex = "^([0-5]?[0-9])$"
        stepped_repetition_regex = "^([1-5]?[0-9])-([1-5]?[0-9])/([1-5]?[0-9])$"

        if minute == "*":
            return True
        elif "-" in minute and "/" in minute:
            # For crontab entries like  example: 10-59/15
            result = re.match(stepped_repetition_regex, minute)
            return result
        elif "," in minute:
            for min_ in minute.split(","):
                if not re.match(min_regex, min_):
                    return False
            return True
        else:
            minute = minute.replace("*/", "")
            if re.match(min_regex, minute):
                return True
            else:
                return False

    def _check_hour(self, hour):
        """Check if cron hour is valid or not."""
        hour_regex = "^(2[0-4]|[0-1]?[0-9])$"
        if hour == "*":
            return True
        elif "," in hour:
            for hr in hour.split(","):
                if not re.match(hour_regex, hr):
                    return False
            return True
        else:
            hour = hour.replace("*/", "")
            if re.match(hour_regex, hour):
                return True
            else:
                return False

    def _check_day(self, day):
        """Check if cron day is valid or not."""
        dayRegex = "^(3[0-1]|[0-2]?[0-9])$"
        if day == "*":
            return True
        elif "," in day:
            for d in day.split(","):
                if not re.match(dayRegex, d):
                    return False
            return True
        else:
            day = day.replace("*/", "")
            if re.match(dayRegex, day):
                return True
            else:
                return False

    def _check_month(self, month):
        """Check if cron month is valid or not."""
        month_regex = "^(0?[0-9]|1[0-2]|JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)$"
        if month == "*":
            return True
        elif "," in month:
            for mon in month.split(","):
                if not re.match(month_regex, mon):
                    return False
            return True
        else:
            month = month.replace("*/", "")
            if re.match(month_regex, month):
                return True
            else:
                return False

    def _check_week_day(self, weekday):
        """Check if cron week is valid or not."""
        week_day_regex = "(0?[0-6]|MON|TUE|WED|THU|FRI|SAT|SUN)"
        if weekday == "*":
            return True
        elif "," in weekday:
            for day in weekday.split(","):
                if not re.match(week_day_regex, day):
                    return False
            return True
        else:
            weekday = weekday.replace("*/", "")
            if re.match(week_day_regex, weekday):
                return True
            else:
                return False

    def validate_cron(self, cron):
        """Check if cron is valid or not."""
        split_cron = cron.split()

        if len(split_cron) != 5:
            return False

        # List with all of ours functions
        checks = [self._check_minute, self._check_hour, self._check_day, self._check_month, self._check_week_day]

        for function, element in zip(checks, split_cron, strict=True):
            if function(element):
                continue
            else:
                return False
        return True


def extend_with_default(validator_class: type) -> type:
    """We can't use extend_validator_with because we need to keep the original validating
    function in this case.
    """

    original_validator_func = validator_class.VALIDATORS["properties"]

    def set_defaults(
        validator, properties: dict[str, Any], instance: dict[str, Any], schema: dict[str, Any]
    ) -> Generator:
        # extend dictionary with default values *before* validating them.
        # this enables us to also validate the default values themselves.
        for property, subschema in properties.items():
            if "default" in subschema:
                instance.setdefault(property, subschema["default"])

        yield from original_validator_func(
            validator,
            properties,
            instance,
            schema,
        )

    return extend(validator_class, {"properties": set_defaults})


# generally, most custom types can still be defined as a subset of the primitive types defined
# in the JSON Schema spec (array, boolean, integer, string, etc).
#
# in those cases, we don't need to implement a new type. it is enough to either implement a new
# format checker with a custom regex format as validation (for example when the primitive type is
# a string), and/or a new validator with a custom function. here are a few toy examples of that.
@BASE_FORMAT_CHECKER.cls_checks("job-name", raises=(ValueError))
def is_job_name(instance) -> bool:
    """this is a custom format function that validates against a pre-determined regex pattern"""

    # kebab-case
    pattern = r"^([a-z][a-z0-9]*)(-[a-z0-9]+)*$"

    if re.match(pattern, instance):
        return True

    raise ValueError(f"{instance} is not a valid kebab-case job name (regex pattern: '{pattern}'")


@BASE_FORMAT_CHECKER.cls_checks("pipeline-name", raises=(ValueError))
def is_pipeline_name(instance) -> bool:
    """this is a custom format function that validates against a pre-determined regex pattern"""

    # Upper_Snake_Case
    # also allow values like Some_SQL_Pipeline
    pattern = r"^([A-Z][a-z0-9]*|[A-Z0-9]*)(_[A-Z][a-z0-9]*|_[A-Z0-9]*)*$"

    if re.match(pattern, instance):
        return True

    raise ValueError(f"{instance} is not a valid Upper_Snake_Case pipeline-name (regex pattern: '{pattern}'")


@BASE_FORMAT_CHECKER.cls_checks("jinja2-file", raises=(ValueError))
def is_sql_jinja2_file(instance) -> bool:
    """this is a custom format function that validates if
        - instance is a valid URI reference
        - instance is a SQL Jinja2 file (checked via file extension)

    intentionally very basic for now just to serve as another example.
    """
    # use the prebuilt uri-reference validator
    uri_checker = BASE_FORMAT_CHECKER.checkers["uri-reference"][0]

    # Check file extension being either  *.sql or *.sql.jinja2
    pattern = r"^.*\.sql$|^.*\.sql\.jinja2$"

    if uri_checker(instance):
        if re.match(pattern, instance):
            return True
    raise ValueError(f"{instance} is not a valid URI / *.sql.jinja2 / *.sql file")


@BASE_FORMAT_CHECKER.cls_checks("service-name", raises=(ValueError))
def is_service_name(instance) -> bool:
    """this is a custom format function that validates against a pre-determined regex pattern"""

    # lower_snake_case
    pattern = r"^([a-z][a-z0-9]*)(_[a-z0-9]+)*$"

    if re.match(pattern, instance):
        return True

    raise ValueError(f"{instance} is not a valid lower_snake_case service_name (regex pattern: '{pattern}'")


@BASE_FORMAT_CHECKER.cls_checks("cron-schedule", raises=(ValueError))
def is_cron_schedule(instance) -> bool:
    """this is a custom format function that validates against a pre-determined pattern"""
    # init cron validator class
    cv = CronValidator()

    if cv.validate_cron(instance):
        return True

    raise ValueError(f"{instance} is not a valid cron schedule")
