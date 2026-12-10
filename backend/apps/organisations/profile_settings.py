from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import UserProfile


class AccountProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(max_length=150, allow_blank=True, required=False)
    preferred_name = serializers.CharField(max_length=80, allow_blank=True, required=False)
    work_type = serializers.ChoiceField(
        choices=(
            ("retail_owner", "Business owner"),
            ("manager", "Manager"),
            ("sales", "Sales"),
            ("accounting", "Accounting"),
            ("other", "Other"),
            ("", "Not specified"),
        ),
        required=False,
    )
    quiet_hours_start = serializers.TimeField(
        format="%H:%M", input_formats=["%H:%M"], allow_null=True, required=False
    )
    quiet_hours_end = serializers.TimeField(
        format="%H:%M", input_formats=["%H:%M"], allow_null=True, required=False
    )
    quiet_days = serializers.ListField(
        child=serializers.ChoiceField(
            choices=(
                ("mon", "Monday"),
                ("tue", "Tuesday"),
                ("wed", "Wednesday"),
                ("thu", "Thursday"),
                ("fri", "Friday"),
                ("sat", "Saturday"),
                ("sun", "Sunday"),
            )
        ),
        required=False,
    )

    class Meta:
        model = UserProfile
        fields = (
            "full_name",
            "preferred_name",
            "work_type",
            "personalized_greetings",
            "break_reminder_minutes",
            "quiet_hours_start",
            "quiet_hours_end",
            "quiet_days",
        )

    def validate(self, attrs):
        start = attrs.get("quiet_hours_start", getattr(self.instance, "quiet_hours_start", None))
        end = attrs.get("quiet_hours_end", getattr(self.instance, "quiet_hours_end", None))
        if bool(start) != bool(end):
            raise serializers.ValidationError(
                {"quiet_hours_end": "Set both quiet-hours times, or leave both empty."}
            )
        if start and start == end:
            raise serializers.ValidationError(
                {"quiet_hours_end": "Quiet-hours start and end must be different."}
            )
        return attrs


def account_profile_data(profile):
    return AccountProfileSerializer(profile).data


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def account_profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "PATCH":
        serializer = AccountProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
    else:
        serializer = AccountProfileSerializer(profile)
    return Response({"email": request.user.email, **serializer.data})
