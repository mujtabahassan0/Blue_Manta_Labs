import uuid
from typing import Any, List, Set

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.hashers import check_password as django_check_password
from django.contrib.auth.hashers import make_password as django_make_password
from django.db import models
from django.utils.translation import gettext_lazy as _


class PlatformAdmins(models.Model):
    id = models.AutoField(primary_key=True)
    email = models.EmailField(_("email address"), unique=True)
    username = models.CharField(_("username"), max_length=150, unique=True, blank=True)
    password = models.CharField(_("password"), max_length=128)
    first_name = models.CharField(_("first name"), max_length=150, default="")
    last_name = models.CharField(_("last name"), max_length=150, default="")
    phone_number = models.CharField(_("phone number"), max_length=20, default="")
    is_verified = models.BooleanField(_("is verified"), default=False)
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)
    last_login = models.DateTimeField(_("last login"), null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: List[str] = []

    objects: models.Manager["PlatformAdmins"] = models.Manager()

    class Meta:
        verbose_name = _("Platform Admin")
        verbose_name_plural = _("Platform Admins")
        db_table = "platform_admins"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.username:
            if self.email:
                base_username = self.email.split("@")[0]
                username = base_username
                counter = 1
                while self.__class__.objects.filter(username=username).exists():
                    username = f"{base_username}{counter}"
                    counter += 1
                self.username = username
            else:
                self.username = str(uuid.uuid4())[:8]

        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.email

    def check_password(self, raw_password: str) -> bool:
        return django_check_password(raw_password, self.password)

    def set_password(self, raw_password: str) -> None:
        self.password = django_make_password(raw_password)

    def get_username(self) -> str:
        return getattr(self, self.USERNAME_FIELD)

    @property
    def is_anonymous(self) -> bool:
        return False

    @property
    def is_authenticated(self) -> bool:
        return True

    def has_perm(self, perm: str, obj: Any = None) -> bool:
        return self.is_active

    def has_module_perms(self, app_label: str) -> bool:
        return self.is_active

    def get_all_permissions(self, obj: Any = None) -> Set[str]:
        return set()

    def get_group_permissions(self, obj: Any = None) -> Set[str]:
        return set() 