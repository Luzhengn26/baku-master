"""Customer Feedbacks has a dynamic list of fields but there is no API to list them yet unfortunately.

This should be updated manually until khoros provides a API to list customer feedbacks fiels.

@see: https://devcenter.spredfast.com/api/conversations-v2/analytics/metadata/getv2analyticsexportexporttypefields
"""

customer_feedback_fields = [
    {
        "display_name": "Customer Feedback Fields",
        "fields": [
            {"display_name": "Date", "id": 279},
            {"display_name": "Initiatives", "id": 47},
            {"display_name": "Account", "id": 51},
            {"display_name": "Labels", "id": 70},
            {"display_name": "Stream Item URL", "id": 167},
            {"display_name": "Comment", "id": 169},
            {"display_name": "Author Username", "id": 186},
            {"display_name": "Agent Name", "id": 197},
            {"display_name": "Agent Username", "id": 198},
            {"display_name": "Author Display Name", "id": 280},
            {"display_name": "NPS Rating", "id": 281},
        ],
        "name": "CUSTOMER_FEEDBACK",
    }
]
