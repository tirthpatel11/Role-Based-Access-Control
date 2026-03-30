from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from .models import Permission, Role, User


class ModelTests(TestCase):
    """Validate model-level permission logic."""

    def setUp(self):
        self.perm_read = Permission.objects.create(name="read_article")
        self.perm_write = Permission.objects.create(name="write_article")
        self.role_editor = Role.objects.create(name="Editor")
        self.role_editor.permissions.set([self.perm_read, self.perm_write])

        self.role_viewer = Role.objects.create(name="Viewer")
        self.role_viewer.permissions.set([self.perm_read])

        self.user = User.objects.create_user(username="alice", password="pass1234")
        self.user.roles.add(self.role_viewer)

    def test_user_has_permission_via_role(self):
        self.assertTrue(self.user.has_rbac_permission("read_article"))

    def test_user_lacks_permission(self):
        self.assertFalse(self.user.has_rbac_permission("write_article"))

    def test_user_gains_permission_after_role_change(self):
        self.user.roles.add(self.role_editor)
        self.assertTrue(self.user.has_rbac_permission("write_article"))

    def test_get_all_permissions_flat(self):
        self.user.roles.add(self.role_editor)
        codenames = set(self.user.get_all_permissions_flat().values_list("name", flat=True))
        self.assertEqual(codenames, {"read_article", "write_article"})


class PermissionAPITests(TestCase):
    """CRUD operations on Permission via the REST API."""

    def setUp(self):
        self.client = APIClient()

    def test_create_permission(self):
        resp = self.client.post("/api/permissions/", {
            "name": "delete_article",
        })
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["name"], "delete_article")

    def test_list_permissions(self):
        Permission.objects.create(name="p1")
        Permission.objects.create(name="p2")
        resp = self.client.get("/api/permissions/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["count"], 2)

    def test_retrieve_permission(self):
        perm = Permission.objects.create(name="p1")
        resp = self.client.get(f"/api/permissions/{perm.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["name"], "p1")

    def test_update_permission(self):
        perm = Permission.objects.create(name="p1")
        resp = self.client.patch(
            f"/api/permissions/{perm.pk}/",
            {"name": "p1_updated"},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data["name"], "p1_updated")

    def test_delete_permission(self):
        perm = Permission.objects.create(name="p1")
        resp = self.client.delete(f"/api/permissions/{perm.pk}/")
        self.assertEqual(resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Permission.objects.filter(pk=perm.pk).exists())

    def test_unique_name(self):
        self.client.post("/api/permissions/", {"name": "dup"})
        resp = self.client.post("/api/permissions/", {"name": "dup"})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)


class RoleAPITests(TestCase):
    """CRUD + permission assignment on Role."""

    def setUp(self):
        self.client = APIClient()
        self.perm = Permission.objects.create(name="p1")

    def test_create_role_with_permissions(self):
        resp = self.client.post(
            "/api/roles/",
            {"name": "Admin", "permission_ids": [self.perm.pk]},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(resp.data["permissions"]), 1)

    def test_update_role_permissions(self):
        role = Role.objects.create(name="R1")
        resp = self.client.patch(
            f"/api/roles/{role.pk}/",
            {"permission_ids": [self.perm.pk]},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["permissions"]), 1)


class UserAPITests(TestCase):
    """CRUD + role-assignment on User."""

    def setUp(self):
        self.client = APIClient()
        self.perm = Permission.objects.create(name="view_dashboard")
        self.role = Role.objects.create(name="Viewer")
        self.role.permissions.add(self.perm)

    def test_create_user_with_roles(self):
        resp = self.client.post(
            "/api/users/",
            {"username": "bob", "password": "securepass1", "role_ids": [self.role.pk]},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data["roles"][0]["name"], "Viewer")

    def test_assign_roles_action(self):
        user = User.objects.create_user(username="carol", password="pass")
        resp = self.client.post(
            f"/api/users/{user.pk}/assign-roles/",
            {"role_ids": [self.role.pk]},
            format="json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data["roles"]), 1)

    def test_user_permissions_action(self):
        user = User.objects.create_user(username="dave", password="pass")
        user.roles.add(self.role)
        resp = self.client.get(f"/api/users/{user.pk}/permissions/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data[0]["name"], "view_dashboard")


class CheckPermissionAPITests(TestCase):
    """Test the standalone permission-check endpoint."""

    def setUp(self):
        self.client = APIClient()
        perm = Permission.objects.create(name="edit_settings")
        role = Role.objects.create(name="Admin")
        role.permissions.add(perm)
        self.user = User.objects.create_user(username="eve", password="pass")
        self.user.roles.add(role)

    def test_user_has_permission(self):
        resp = self.client.get(
            "/api/check-permission/",
            {"user_id": self.user.pk, "permission_name": "edit_settings"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(resp.data["has_permission"])

    def test_user_lacks_permission(self):
        resp = self.client.get(
            "/api/check-permission/",
            {"user_id": self.user.pk, "permission_name": "delete_settings"},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertFalse(resp.data["has_permission"])

    def test_nonexistent_user(self):
        resp = self.client.get(
            "/api/check-permission/",
            {"user_id": 99999, "permission_name": "edit_settings"},
        )
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_missing_params(self):
        resp = self.client.get("/api/check-permission/")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
