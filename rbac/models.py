from django.contrib.auth.models import AbstractUser
from django.db import models


class Permission(models.Model):
    """Atomic permission that can be assigned to roles."""

    name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Role(models.Model):
    """
    Groups a set of permissions under a named role.
    Roles are hierarchical-capable through the M2M with permissions.
    """

    name = models.CharField(max_length=100, unique=True)
    permissions = models.ManyToManyField(
        Permission, related_name="roles", blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class User(AbstractUser):
    """Custom user with role-based access control via M2M to Role."""

    roles = models.ManyToManyField(Role, related_name="users", blank=True)

    def has_rbac_permission(self, name: str) -> bool:
        """Return True if any of the user's roles grant the given permission."""
        return Permission.objects.filter(
            name=name,
            roles__users=self,
        ).exists()

    def get_all_permissions_flat(self):
        """Return a flat queryset of all distinct permissions across all roles."""
        return Permission.objects.filter(roles__users=self).distinct()
