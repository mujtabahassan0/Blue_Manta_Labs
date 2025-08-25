from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.decorators import action
from django.db.models import Q

from apps.accounts.permissions import IsOrganizationAuthenticated, IsPlatformAdmin
from apps.accounts.models.admin_models import PlatformAdmins
from apps.accounts.models.organization_models import Organization

from ..models.datasource import DataSource
from ..serializers.datasource import (
    DataSourceSerializer,
    DataSourceCreateSerializer
)
from ..utils import document_processor

import logging
import os
import tempfile

logger = logging.getLogger(__name__)


class DataSourceViewSet(viewsets.ModelViewSet):
    queryset = DataSource.objects.all()
    serializer_class = DataSourceSerializer
    permission_classes = [IsOrganizationAuthenticated]

    def get_queryset(self):
        if (
            hasattr(self.request, "user")
            and hasattr(self.request.user, "id")
            and not self.request.user.is_anonymous
        ):
            return self.queryset.filter(chatbot_id__organization=self.request.user)
        return self.queryset.none()

    def get_serializer_class(self):
        if self.action == "create":
            return DataSourceCreateSerializer
        return DataSourceSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        chatbot = serializer.validated_data.get("chatbot_id")
        if chatbot.organization != request.user:
            return Response(
                {"error": "You can only add data sources to your own chatbots"},
                status=status.HTTP_403_FORBIDDEN,
            )

        processing_result = None
        uploaded_file = serializer.validated_data.get("file")
        source_type = serializer.validated_data.get("source_type")

        if (
            source_type in ["pdf", "docx", "txt", "csv", "xlsx", "xls"]
            and uploaded_file
        ):
            try:
                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=f".{source_type}"
                ) as temp_file:
                    for chunk in uploaded_file.chunks():
                        temp_file.write(chunk)
                    temp_file_path = temp_file.name

                processing_result = document_processor.process_document(
                    file_path=temp_file_path,
                    file_type=source_type,
                    chatbot_id=chatbot.id,
                    datasource_id=None,
                )

                text_content = document_processor.extract_text_from_file(
                    temp_file_path, source_type
                )

                os.unlink(temp_file_path)

                if processing_result.get("success"):
                    serializer.validated_data["content"] = text_content[:5000]
                    data_source = serializer.save()

                    document_processor.update_datasource_id(
                        collection_name=processing_result.get("collection_name"),
                        datasource_id=data_source.id,
                    )

                    response_serializer = DataSourceSerializer(
                        data_source, context={"request": request}
                    )
                    headers = self.get_success_headers(response_serializer.data)
                    return Response(
                        {
                            "message": "Data source created and processed successfully",
                            "data": response_serializer.data,
                            "processing_info": {
                                "chunks_created": processing_result.get("chunks_count"),
                                "embeddings_stored": processing_result.get(
                                    "embeddings_count"
                                ),
                                "collection_name": processing_result.get(
                                    "collection_name"
                                ),
                            },
                        },
                        status=status.HTTP_201_CREATED,
                        headers=headers,
                    )
                else:
                    data_source = serializer.save()
                    response_serializer = DataSourceSerializer(
                        data_source, context={"request": request}
                    )
                    headers = self.get_success_headers(response_serializer.data)
                    return Response(
                        {
                            "message": "Data source created but processing failed",
                            "data": response_serializer.data,
                            "processing_error": processing_result.get("message"),
                        },
                        status=status.HTTP_201_CREATED,
                        headers=headers,
                    )

            except Exception as e:
                if "temp_file_path" in locals():
                    try:
                        os.unlink(temp_file_path)
                    except:
                        pass

                data_source = serializer.save()
                response_serializer = DataSourceSerializer(
                    data_source, context={"request": request}
                )
                headers = self.get_success_headers(response_serializer.data)
                return Response(
                    {
                        "message": "Data source created but processing failed",
                        "data": response_serializer.data,
                        "processing_error": str(e),
                    },
                    status=status.HTTP_201_CREATED,
                    headers=headers,
                )

        data_source = serializer.save()
        response_serializer = DataSourceSerializer(
            data_source, context={"request": request}
        )
        headers = self.get_success_headers(response_serializer.data)
        return Response(
            {
                "message": "Data source created successfully",
                "data": response_serializer.data,
            },
            status=status.HTTP_201_CREATED,
            headers=headers,
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.chatbot_id.organization != request.user:
            return Response(
                {"error": "You can only delete data sources from your own chatbots"},
                status=status.HTTP_403_FORBIDDEN,
            )

        file_deleted = False
        embeddings_deleted = False
        embeddings_count = 0

        try:
            if instance.file:
                try:
                    instance.file.delete(save=False)
                    file_deleted = True
                    logger.info(
                        f"Deleted S3 file for datasource {instance.id}: {instance.file.name}"
                    )
                except Exception as e:
                    logger.error(
                        f"Error deleting S3 file for datasource {instance.id}: {str(e)}"
                    )

            if instance.source_type in ["pdf", "docx", "txt", "csv", "xlsx", "xls"]:
                try:
                    collection_name = document_processor.create_collection_name(
                        instance.chatbot_id.id
                    )
                    deletion_result = document_processor.delete_datasource_embeddings(
                        collection_name, instance.id
                    )
                    embeddings_deleted = deletion_result.get("success", False)
                    embeddings_count = deletion_result.get("deleted_count", 0)
                    logger.info(
                        f"Embeddings deletion result for datasource {instance.id}: {deletion_result}"
                    )
                except Exception as e:
                    logger.error(
                        f"Error deleting embeddings for datasource {instance.id}: {str(e)}"
                    )

        except Exception as e:
            logger.error(f"Error during datasource cleanup for {instance.id}: {str(e)}")

        self.perform_destroy(instance)

        message = "Data source deleted successfully"
        return Response({"message": message}, status=status.HTTP_200_OK)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        
        search_by = request.query_params.get('search_by')
        if search_by:
            queryset = queryset.filter(
                Q(chatbot_id__name__icontains=search_by) |
                Q(file_name__icontains=search_by)
            )
        
        page_size = int(request.query_params.get('page_size', 10))
        page = int(request.query_params.get('page', 1))
        start = (page - 1) * page_size
        end = start + page_size
        total_count = queryset.count()
        paginated_queryset = queryset[start:end]
        
        serializer = self.get_serializer(paginated_queryset, many=True)
        return Response({
            "data_sources": serializer.data,
            "total_count": total_count,
            "page": page,
            "page_size": page_size,
            "total_pages": (total_count + page_size - 1) // page_size
        })

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], permission_classes=[IsPlatformAdmin])
    def organization_data_sources(self, request):
        if not isinstance(request.user, PlatformAdmins):
            return Response(
                {"error": "This endpoint is only accessible by Platform Admins"},
                status=status.HTTP_403_FORBIDDEN,
            )
        org_id = request.query_params.get("organization_id")
        if not org_id:
            return Response({"error": "organization_id is required"}, status=400)
        try:
            organization = Organization.objects.get(id=org_id)
        except Organization.DoesNotExist:
            return Response({"error": "Organization not found"}, status=404)
        try:
            data_sources = DataSource.objects.filter(chatbot_id__organization=organization)
            
            search_by = request.query_params.get('search_by')
            if search_by:
                data_sources = data_sources.filter(
                    Q(chatbot_id__name__icontains=search_by) |
                    Q(file_name__icontains=search_by)
                )
            
            page_size = int(request.query_params.get('page_size', 10))
            page = int(request.query_params.get('page', 1))
            start = (page - 1) * page_size
            end = start + page_size
            total_count = data_sources.count()
            paginated_data_sources = data_sources[start:end]
            
            serializer = self.get_serializer(paginated_data_sources, many=True)
            return Response({
                'organization': {
                    'id': organization.id,
                    'name': f"{organization.first_name} {organization.last_name}",
                    'contact_email': organization.contact_email
                },
                'data_sources': serializer.data,
                'total_count': total_count,
                'page': page,
                'page_size': page_size,
                'total_pages': (total_count + page_size - 1) // page_size
            })
        except Exception as e:
            return Response(
                {"error": f"Failed to fetch data sources: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ) 