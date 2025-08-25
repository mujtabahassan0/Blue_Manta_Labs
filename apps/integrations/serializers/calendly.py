from rest_framework import serializers


class CalendlyAuthSerializer(serializers.Serializer):
    code = serializers.CharField(required=True)
    code_verifier = serializers.CharField(required=False, allow_blank=True)


class CalendlyEventMembershipSerializer(serializers.Serializer):
    buffered_end_time = serializers.DateTimeField()
    buffered_start_time = serializers.DateTimeField()
    user = serializers.CharField()
    user_email = serializers.CharField()
    user_name = serializers.CharField()


class CalendlyLocationSerializer(serializers.Serializer):
    join_url = serializers.CharField(required=False, allow_null=True)
    status = serializers.CharField(required=False, allow_null=True)
    type = serializers.CharField(required=False, allow_null=True)
    location = serializers.CharField(
        required=False, allow_null=True
    )  # Some events have location instead of join_url
    additional_info = serializers.CharField(required=False, allow_null=True)


class CalendlyInviteesCounterSerializer(serializers.Serializer):
    active = serializers.IntegerField()
    limit = serializers.IntegerField()
    total = serializers.IntegerField()


class CalendlyCalendarEventSerializer(serializers.Serializer):
    external_id = serializers.CharField()
    kind = serializers.CharField()


class CalendlyEventSerializer(serializers.Serializer):
    uri = serializers.CharField()
    name = serializers.CharField()
    status = serializers.CharField()
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()
    event_type = serializers.CharField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
    event_guests = serializers.ListField(
        child=serializers.DictField(), required=False, default=list
    )
    event_memberships = serializers.ListField(
        child=CalendlyEventMembershipSerializer(), required=False, default=list
    )
    location = CalendlyLocationSerializer(required=False)
    invitees_counter = CalendlyInviteesCounterSerializer()
    calendar_event = CalendlyCalendarEventSerializer(required=False)
    meeting_notes_html = serializers.CharField(allow_null=True)
    meeting_notes_plain = serializers.CharField(allow_null=True)


class CalendlyIntervalSerializer(serializers.Serializer):
    from_time = serializers.TimeField(source="from")
    to = serializers.TimeField()


class CalendlyAvailabilityRuleSerializer(serializers.Serializer):
    type = serializers.CharField()
    wday = serializers.IntegerField(required=False)
    interval = CalendlyIntervalSerializer()


class CalendlyAvailabilityScheduleSerializer(serializers.Serializer):
    schedule_name = serializers.CharField()
    timezone = serializers.CharField()
    rules = serializers.ListField(child=CalendlyAvailabilityRuleSerializer())


class CalendlyCancelRescheduleSerializer(serializers.Serializer):
    meeting_uri = serializers.CharField(
        required=True, help_text="The URI of the meeting to cancel"
    )
    reason = serializers.CharField(
        required=False,
        default="Meeting cancelled by host",
        help_text="Reason for cancellation",
    )
    new_start_time = serializers.DateTimeField(
        required=False, help_text="New start time for the rescheduled meeting"
    )
    new_end_time = serializers.DateTimeField(
        required=False, help_text="New end time for the rescheduled meeting"
    )
    reschedule = serializers.BooleanField(
        required=False,
        default=False,
        help_text="Whether to create a new meeting with the same details",
    )


class CalendlyCreateEventSerializer(serializers.Serializer):
    event_type_uri = serializers.CharField(
        required=True, help_text="The URI of the event type to create an event for"
    )
    start_time = serializers.DateTimeField(
        required=True, help_text="Start time for the event"
    )
    end_time = serializers.DateTimeField(
        required=True, help_text="End time for the event"
    )
    invitee_email = serializers.EmailField(
        required=False, help_text="Email of the invitee"
    )
    invitee_name = serializers.CharField(
        required=False, help_text="Name of the invitee"
    )
    location_type = serializers.ChoiceField(
        choices=["google_conference", "zoom_conference", "teams_conference", "custom"],
        required=False,
        default="google_conference",
        help_text="Type of meeting location",
    )
    custom_location = serializers.CharField(
        required=False, help_text="Custom location URL or description"
    )
    notes = serializers.CharField(
        required=False, help_text="Additional notes for the event"
    )


class CalendlyAvailableTimesSerializer(serializers.Serializer):
    event_type_uri = serializers.CharField(
        required=True, help_text="The URI of the event type to check availability for"
    )
    start_time = serializers.DateTimeField(
        required=True,
        help_text="Start of the date range to check (must be in the future)",
    )
    end_time = serializers.DateTimeField(
        required=True,
        help_text="End of the date range to check (max 7 days from start_time)",
    )


class CalendlyCreateEventTypeSerializer(serializers.Serializer):
    """
    Serializer for creating one-off event types in Calendly.
    Note: Calendly API v2 only supports one-off event types, not regular event types.
    """

    name = serializers.CharField(
        required=True, max_length=255, help_text="Name of the one-off event type"
    )
    description = serializers.CharField(
        required=False, allow_blank=True, help_text="Description of the event type"
    )
    duration = serializers.IntegerField(
        required=True,
        min_value=5,
        max_value=720,
        help_text="Duration in minutes (5-720)",
    )
    kind = serializers.ChoiceField(
        choices=["solo", "group"],
        required=False,
        default="solo",
        help_text="Type of event (not used in one-off)",
    )
    color = serializers.RegexField(
        regex=r"^#[0-9A-Fa-f]{6}$",
        required=False,
        default="#0069ff",
        help_text="Hex color code (for display only)",
    )
    active = serializers.BooleanField(
        required=False,
        default=True,
        help_text="Whether the event type is active (for display only)",
    )
    booking_method = serializers.ChoiceField(
        choices=["instant", "confirmation_required"],
        required=False,
        default="instant",
        help_text="Booking method (for display only)",
    )
    location_type = serializers.ChoiceField(
        choices=["ask_invitee", "phone", "video", "in_person", "custom"],
        required=False,
        default="ask_invitee",
        help_text="Location type (for display only)",
    )
    location_details = serializers.CharField(
        required=False, allow_blank=True, help_text="Custom location details"
    )
    days_available = serializers.IntegerField(
        required=False,
        default=30,
        min_value=1,
        max_value=365,
        help_text="Number of days the event type will be available",
    )

    def validate(self, attrs):
        location_type = attrs.get("location_type")
        location_details = attrs.get("location_details")

        if location_type == "custom" and not location_details:
            raise serializers.ValidationError(
                {
                    "location_details": 'Location details are required when location_type is "custom"'
                }
            )

        return attrs 