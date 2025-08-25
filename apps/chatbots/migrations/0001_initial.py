import apps.chatbots.s3_config
import apps.chatbots.services
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Chatbot",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=255)),
                (
                    "logo",
                    models.ImageField(
                        blank=True,
                        null=True,
                        storage=apps.chatbots.s3_config.ChatbotLogoS3Storage(),
                        upload_to=apps.chatbots.services.chatbot_logo_upload_path,
                    ),
                ),
                ("system_prompt", models.TextField()),
                (
                    "text_prompt",
                    models.JSONField(
                        blank=True,
                        default=dict,
                        help_text="Text prompt in multiple languages. Format: {'tp_es': 'Spanish text', 'tp_eng': 'English text'}",
                        null=True,
                    ),
                ),
                (
                    "header_color",
                    models.CharField(
                        blank=True,
                        help_text="Header color in hex format (e.g., #FF0000)",
                        max_length=7,
                        null=True,
                    ),
                ),
                (
                    "user_message_bubble_color",
                    models.CharField(
                        blank=True,
                        help_text="User message bubble color in hex format (e.g., #FF0000)",
                        max_length=7,
                        null=True,
                    ),
                ),
                (
                    "bot_message_bubble_color",
                    models.CharField(
                        blank=True,
                        help_text="Bot message bubble color in hex format (e.g., #FF0000)",
                        max_length=7,
                        null=True,
                    ),
                ),
                (
                    "user_text_color",
                    models.CharField(
                        blank=True,
                        help_text="User text color in hex format (e.g., #FF0000)",
                        max_length=7,
                        null=True,
                    ),
                ),
                (
                    "bot_text_color",
                    models.CharField(
                        blank=True,
                        help_text="Bot text color in hex format (e.g., #FF0000)",
                        max_length=7,
                        null=True,
                    ),
                ),
                (
                    "send_button_color",
                    models.CharField(
                        blank=True,
                        help_text="Send button color in hex format (e.g., #FF0000)",
                        max_length=7,
                        null=True,
                    ),
                ),
                (
                    "image",
                    models.ImageField(
                        blank=True,
                        null=True,
                        storage=apps.chatbots.s3_config.ChatbotImageS3Storage(),
                        upload_to=apps.chatbots.services.chatbot_image_upload_path,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="accounts.organization",
                    ),
                ),
            ],
            options={
                "verbose_name": "Chatbot",
                "verbose_name_plural": "Chatbots",
                "db_table": "chatbots",
            },
        ),
        migrations.CreateModel(
            name="Conversation",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("visitor_id", models.CharField(max_length=255)),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("ended_at", models.DateTimeField(blank=True, null=True)),
                (
                    "last_activity_at",
                    models.DateTimeField(default=django.utils.timezone.now),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("appointment_request", "Appointment Request"),
                            ("pricing", "Pricing"),
                            ("faq", "Faq"),
                            ("follow_up_needed", "Follow Up Needed"),
                            ("general_inquiry", "General Inquiry"),
                        ],
                        default="general_inquiry",
                        max_length=255,
                    ),
                ),
                (
                    "chatbot_id",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="chatbots.chatbot",
                    ),
                ),
            ],
            options={
                "verbose_name": "Conversation",
                "verbose_name_plural": "Conversations",
                "db_table": "conversations",
            },
        ),
        migrations.CreateModel(
            name="DataSource",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "source_type",
                    models.CharField(
                        choices=[
                            ("pdf", "Pdf"),
                            ("docx", "Docx"),
                            ("txt", "Txt"),
                            ("csv", "Csv"),
                            ("xlsx", "Xlsx"),
                            ("xls", "Xls"),
                        ],
                        max_length=255,
                    ),
                ),
                ("content", models.TextField()),
                (
                    "file",
                    models.FileField(
                        blank=True,
                        null=True,
                        storage=apps.chatbots.s3_config.DataSourceS3Storage(),
                        upload_to=apps.chatbots.services.datasource_upload_path,
                    ),
                ),
                ("file_name", models.CharField(blank=True, max_length=255, null=True)),
                ("last_synced_at", models.DateTimeField(auto_now_add=True)),
                (
                    "chatbot_id",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="chatbots.chatbot",
                    ),
                ),
            ],
            options={
                "verbose_name": "DataSource",
                "verbose_name_plural": "DataSources",
                "db_table": "data_sources",
            },
        ),
        migrations.CreateModel(
            name="Message",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "sender",
                    models.CharField(
                        choices=[("visitor", "Visitor"), ("bot", "Bot")], max_length=255
                    ),
                ),
                ("content", models.TextField()),
                ("sent_at", models.DateTimeField(auto_now_add=True)),
                (
                    "conversation_id",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="chatbots.conversation",
                    ),
                ),
            ],
            options={
                "verbose_name": "Message",
                "verbose_name_plural": "Messages",
                "db_table": "messages",
            },
        ),
        migrations.CreateModel(
            name="Visitor",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("anon_id", models.CharField(max_length=255)),
                ("ip_address", models.CharField(max_length=255)),
                ("email", models.EmailField(blank=True, max_length=254, null=True)),
                ("name", models.CharField(blank=True, max_length=255, null=True)),
                ("first_seen_at", models.DateTimeField(auto_now_add=True)),
                (
                    "organization_id",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="accounts.organization",
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="Appointment",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("scheduled_for", models.DateTimeField()),
                ("calendly_event_id", models.CharField(max_length=255)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("scheduled", "Scheduled"),
                            ("rescheduled", "Rescheduled"),
                            ("cancelled", "Cancelled"),
                        ],
                        max_length=255,
                    ),
                ),
                ("reschedule_url", models.URLField(blank=True, null=True)),
                ("cancel_url", models.URLField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "chatbot_id",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="chatbots.chatbot",
                    ),
                ),
                (
                    "visitor_id",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to="chatbots.visitor",
                    ),
                ),
            ],
            options={
                "verbose_name": "Appointment",
                "verbose_name_plural": "Appointments",
                "db_table": "appointments",
            },
        ),
    ]
