from typing import Any, List, Set

from django.contrib.auth.hashers import check_password as django_check_password
from django.contrib.auth.hashers import make_password as django_make_password
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.chatbots.s3_config import OrganizationLogoS3Storage
from apps.accounts.services import organization_logo_upload_path
from .admin_models import PlatformAdmins


class Organization(models.Model):
    id = models.AutoField(primary_key=True)
    first_name = models.CharField(_("first name"), max_length=150)
    last_name = models.CharField(_("last name"), max_length=150)
    phone_number = models.CharField(_("phone number"), max_length=20)
    contact_email = models.EmailField(_("contact email"), max_length=255, unique=True)
    colors = ArrayField(
        models.CharField(max_length=7),
        default=list,
        blank=True,
        help_text=_("List of color codes (e.g., ['#FF0000', '#00FF00'])"),
    )
    logo = models.ImageField(
        _("logo"), 
        storage=OrganizationLogoS3Storage() if OrganizationLogoS3Storage else None,
        upload_to=organization_logo_upload_path, 
        blank=True, 
        null=True
    )
    password = models.CharField(_("password"), max_length=255)
    created_by = models.ForeignKey(
        PlatformAdmins,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_business_owners",
        verbose_name=_("created by"),
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)
    is_active = models.BooleanField(_("active"), default=True)

    USERNAME_FIELD = "contact_email"
    REQUIRED_FIELDS: List[str] = []

    objects: models.Manager["Organization"] = models.Manager()

    class Meta:
        verbose_name = _("Organization")
        verbose_name_plural = _("Organizations")
        db_table = "organizations"
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.pk is None:
            self.password = django_make_password(self.password)
        super().save(*args, **kwargs)

    def check_password(self, raw_password: str) -> bool:
        return django_check_password(raw_password, self.password)

    def set_password(self, raw_password: str) -> None:
        self.password = django_make_password(raw_password)

    @property
    def is_anonymous(self) -> bool:
        return False

    @property
    def is_authenticated(self) -> bool:
        return True

    def get_username(self) -> str:
        return self.contact_email

    def has_perm(self, perm: str, obj: Any = None) -> bool:
        return self.is_active

    def has_module_perms(self, app_label: str) -> bool:
        return self.is_active

    def get_all_permissions(self, obj: Any = None) -> Set[str]:
        return set()

    def get_group_permissions(self, obj: Any = None) -> Set[str]:
        return set() 