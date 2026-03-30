from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.response import Response

from .models import Permission, Role, User
from .serializers import (
    AssignRolesSerializer,
    CheckPermissionSerializer,
    PermissionSerializer,
    RoleSerializer,
    UserSerializer,
)


class PermissionViewSet(viewsets.ModelViewSet):
    """Full CRUD for permissions."""

    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer


class RoleViewSet(viewsets.ModelViewSet):
    """Full CRUD for roles (including nested permission assignment)."""

    queryset = Role.objects.prefetch_related("permissions").all()
    serializer_class = RoleSerializer


class UserViewSet(viewsets.ModelViewSet):
    """
    CRUD for users.
    Extra actions:
      - POST /users/{pk}/assign_roles/   -> assign roles to a user
      - GET  /users/{pk}/permissions/     -> list effective permissions
    """

    queryset = User.objects.prefetch_related("roles__permissions").all()
    serializer_class = UserSerializer

    @action(detail=True, methods=["post"], url_path="assign-roles")
    def assign_roles(self, request, pk=None):
        """Replace the user's role set with the supplied role IDs."""
        user = self.get_object()
        serializer = AssignRolesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user.roles.set(serializer.validated_data["role_ids"])
        return Response(
            UserSerializer(user).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["get"], url_path="permissions")
    def permissions(self, request, pk=None):
        """Return the flat list of all permissions the user holds."""
        user = self.get_object()
        perms = user.get_all_permissions_flat()
        return Response(PermissionSerializer(perms, many=True).data)


@api_view(["GET"])
def check_permission(request):
    """
    Verify whether a user has a specific permission.

    Query params:
        user_id          – PK of the user
        permission_name  – permission name to check

    Returns:
        { "has_permission": true/false, "user_id": ..., "permission": ... }
    """
    serializer = CheckPermissionSerializer(data=request.query_params)
    serializer.is_valid(raise_exception=True)

    user_id = serializer.validated_data["user_id"]
    permission_name = serializer.validated_data["permission_name"]

    try:
        user = User.objects.get(pk=user_id)
    except User.DoesNotExist:
        return Response(
            {"detail": f"User with id {user_id} not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    return Response({
        "user_id": user.pk,
        "permission": permission_name,
        "has_permission": user.has_rbac_permission(permission_name),
    })
