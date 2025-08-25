from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from apps.accounts.models.admin_models import PlatformAdmins


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    username = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = PlatformAdmins
        fields = (
            "email",
            "username",
            "password",
            "password_confirm",
        )

    def validate(self, attrs):
        email = attrs.get("email")
        if email and PlatformAdmins._default_manager.filter(email=email).exists():
            raise serializers.ValidationError(
                {"email": "Platform Admin with this email address already exists."}
            )

        username = attrs.get("username")
        if (
            username
            and PlatformAdmins._default_manager.filter(username=username).exists()
        ):
            raise serializers.ValidationError(
                {"username": "A user with this username already exists."}
            )

        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords don't match."}
            )

        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        validated_data.pop("password_confirm")

        user = PlatformAdmins(**validated_data)
        user.is_verified = True

        user.set_password(password)

        user.save()

        return user


class PlatformAdminLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs.get("email")
        password = attrs.get("password")

        if not email or not password:
            raise serializers.ValidationError("Must include email and password.")

        return attrs


class PlatformAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformAdmins
        fields = (
            "id",
            "email",
            "username",
            "first_name",
            "last_name",
            "phone_number",
            "is_verified",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at") 