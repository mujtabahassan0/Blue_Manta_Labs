from rest_framework import serializers
from django.contrib.auth.password_validation import validate_password
from apps.accounts.models.organization_models import Organization
from apps.accounts.models.admin_models import PlatformAdmins


class OrganizationLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs.get("email")
        password = attrs.get("password")

        if email and password:
            try:
                organization = Organization._default_manager.get(contact_email=email)
                if not organization.check_password(password):
                    raise serializers.ValidationError("Invalid credentials.")
                if not organization.is_active:
                    raise serializers.ValidationError(
                        "Your organization account has been deactivated. Please contact your administrator to reactivate your account."
                    )

                attrs["organization"] = organization
            except Organization.DoesNotExist:
                raise serializers.ValidationError("Invalid credentials.")
        else:
            raise serializers.ValidationError("Must include email and password.")

        return attrs


class OrganizationSerializer(serializers.ModelSerializer):
    created_by = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = Organization
        fields = (
            "id",
            "first_name",
            "last_name",
            "phone_number",
            "contact_email",
            "colors",
            "logo",
            "password",
            "created_by",
            "created_at",
            "updated_at",
            "is_active",
        )
        read_only_fields = ("id", "created_by", "created_at", "updated_at")

    def get_created_by(self, obj):
        if obj.created_by:
            return {
                "id": obj.created_by.id,
                "email": obj.created_by.email,
                "username": obj.created_by.username,
            }
        return None

    def validate_contact_email(self, value):
        if Organization._default_manager.filter(contact_email=value).exists():
            raise serializers.ValidationError(
                "An organization with this email already exists."
            )
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        request = self.context.get("request")

        if (
            request
            and hasattr(request, "user")
            and getattr(request.user, "is_authenticated", False)
        ):
            if isinstance(request.user, PlatformAdmins):
                validated_data["created_by"] = request.user
        return Organization._default_manager.create(**validated_data)


class OrganizationCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True)
    
    class Meta:
        model = Organization
        fields = (
            "first_name",
            "last_name",
            "phone_number",
            "contact_email",
            "colors",
            "logo",
            "password",
        )

    def validate_contact_email(self, value):
        if Organization._default_manager.filter(contact_email=value).exists():
            raise serializers.ValidationError(
                "An organization with this email already exists."
            )
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        request = self.context.get("request")
        
        if request and hasattr(request, "user") and getattr(request.user, "is_authenticated", False):
            if isinstance(request.user, PlatformAdmins):
                validated_data["created_by"] = request.user

        return Organization._default_manager.create(**validated_data)


class OrganizationUpdateSerializer(serializers.ModelSerializer):
    created_by = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Organization
        fields = (
            "id",
            "first_name",
            "last_name",
            "phone_number",
            "contact_email",
            "colors",
            "logo",
            "password", 
            "created_by",
            "created_at",
            "updated_at",
            "is_active",
        )
        read_only_fields = ("id", "created_by", "created_at", "updated_at")

    def get_created_by(self, obj):
        if obj.created_by:
            return {
                "id": obj.created_by.id,
                "email": obj.created_by.email,
                "username": obj.created_by.username,
            }
        return None

    def validate_password(self, value):
        if value:
            validate_password(value)
        return value

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if password:
            instance.set_password(password)  # Use set_password to hash

        instance.save()
        return instance


class OrganizationResetPasswordOTPSerializer(serializers.Serializer):
    pass


class OrganizationResetPasswordSerializer(serializers.Serializer):
    otp = serializers.CharField(max_length=6, min_length=6)
    new_password = serializers.CharField(
        write_only=True, validators=[validate_password]
    )

    def validate_otp(self, value):
        if not value.isdigit():
            raise serializers.ValidationError("OTP must contain only digits.")
        return value 