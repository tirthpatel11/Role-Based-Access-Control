import streamlit as st
import requests

API_BASE = "http://127.0.0.1:8000/api"


def api_get(path, params=None):
    try:
        r = requests.get(f"{API_BASE}/{path}", params=params, timeout=5)
        r.raise_for_status()
        return r.json()
    except requests.ConnectionError:
        st.error("Cannot reach the Django API. Is the server running on port 8000?")
        return None
    except requests.HTTPError as e:
        st.error(f"API error: {e.response.status_code} — {e.response.text}")
        return None


def api_post(path, data):
    try:
        r = requests.post(f"{API_BASE}/{path}", json=data, timeout=5)
        r.raise_for_status()
        return r.json()
    except requests.ConnectionError:
        st.error("Cannot reach the Django API.")
        return None
    except requests.HTTPError as e:
        st.error(f"API error: {e.response.status_code} — {e.response.text}")
        return None


def api_patch(path, data):
    try:
        r = requests.patch(f"{API_BASE}/{path}", json=data, timeout=5)
        r.raise_for_status()
        return r.json()
    except requests.ConnectionError:
        st.error("Cannot reach the Django API.")
        return None
    except requests.HTTPError as e:
        st.error(f"API error: {e.response.status_code} — {e.response.text}")
        return None


def api_delete(path):
    try:
        r = requests.delete(f"{API_BASE}/{path}", timeout=5)
        if r.status_code == 204:
            return True
        r.raise_for_status()
        return True
    except requests.ConnectionError:
        st.error("Cannot reach the Django API.")
        return False
    except requests.HTTPError as e:
        st.error(f"API error: {e.response.status_code} — {e.response.text}")
        return False


def fetch_all_pages(path):
    """Fetch every page from a paginated DRF list endpoint."""
    items = []
    url = f"{API_BASE}/{path}"
    while url:
        try:
            r = requests.get(url, timeout=5)
            r.raise_for_status()
            data = r.json()
            items.extend(data.get("results", []))
            url = data.get("next")
        except Exception:
            break
    return items


st.set_page_config(page_title="RBAC Dashboard", layout="wide")
st.title("Role Based Access Control Dashboard")

tab_perms, tab_roles, tab_users, tab_check = st.tabs(
    ["Permissions", "Roles", "Users", "Check Permission"]
)


with tab_perms:
    st.header("Permissions")

    with st.expander("Create New Permission", expanded=False):
        with st.form("create_perm"):
            code = st.text_input("Name", placeholder="e.g. edit_article")
            if st.form_submit_button("Create"):
                if code.strip():
                    result = api_post("permissions/", {"name": code.strip()})
                    if result:
                        st.success(f"Permission **{result['name']}** created (id={result['id']})")
                        st.rerun()
                else:
                    st.warning("Codename is required.")

    permissions = fetch_all_pages("permissions/")
    if permissions:
        for p in permissions:
            col1, col2 = st.columns([6, 2])
            col1.code(p["name"])
            if col2.button("🗑️ Delete", key=f"del_perm_{p['id']}"):
                if api_delete(f"permissions/{p['id']}/"):
                    st.success(f"Deleted **{p['name']}**")
                    st.rerun()
    else:
        st.info("No permissions yet. Create one above.")


with tab_roles:
    st.header("Roles")

    all_perms = fetch_all_pages("permissions/")
    perm_options = {p["name"]: p["id"] for p in all_perms}

    with st.expander("➕ Create New Role", expanded=False):
        with st.form("create_role"):
            name = st.text_input("Role Name", placeholder="e.g. Editor")
            selected_perms = st.multiselect(
                "Assign Permissions",
                options=list(perm_options.keys()),
                key="create_role_perms",
            )
            if st.form_submit_button("Create"):
                if name.strip():
                    perm_ids = [perm_options[c] for c in selected_perms]
                    result = api_post(
                        "roles/",
                        {"name": name.strip(), "permission_ids": perm_ids},
                    )
                    if result:
                        st.success(f"Role **{result['name']}** created (id={result['id']})")
                        st.rerun()
                else:
                    st.warning("Role name is required.")

    roles = fetch_all_pages("roles/")
    if roles:
        for r in roles:
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 6, 2])
                col1.subheader(r["name"])
                role_perms = ", ".join(p["name"] for p in r.get("permissions", []))
                col2.write(f"**Permissions:** {role_perms or 'None'}")

                if col3.button("🗑️ Delete", key=f"del_role_{r['id']}"):
                    if api_delete(f"roles/{r['id']}/"):
                        st.success(f"Deleted role **{r['name']}**")
                        st.rerun()

                with col2.expander("Edit Permissions"):
                    current_perm_names = [p["name"] for p in r.get("permissions", [])]
                    new_perm_names = st.multiselect(
                        "Permissions",
                        options=list(perm_options.keys()),
                        default=current_perm_names,
                        key=f"edit_role_perms_{r['id']}",
                    )
                    if st.button("Save", key=f"save_role_{r['id']}"):
                        new_ids = [perm_options[c] for c in new_perm_names]
                        result = api_patch(f"roles/{r['id']}/", {"permission_ids": new_ids})
                        if result:
                            st.success("Permissions updated!")
                            st.rerun()
    else:
        st.info("No roles yet. Create one above.")

with tab_users:
    st.header("Users")

    all_roles = fetch_all_pages("roles/")
    role_options = {r["name"]: r["id"] for r in all_roles}

    with st.expander("➕ Create New User", expanded=False):
        with st.form("create_user"):
            uname = st.text_input("Username", placeholder="e.g. alice")
            email = st.text_input("Email", placeholder="alice@example.com")
            pwd = st.text_input("Password", type="password")
            selected_roles = st.multiselect(
                "Assign Roles",
                options=list(role_options.keys()),
                key="create_user_roles",
            )
            if st.form_submit_button("Create"):
                if uname.strip() and pwd:
                    role_ids = [role_options[r] for r in selected_roles]
                    result = api_post(
                        "users/",
                        {
                            "username": uname.strip(),
                            "email": email,
                            "password": pwd,
                            "role_ids": role_ids,
                        },
                    )
                    if result:
                        st.success(f"User **{result['username']}** created (id={result['id']})")
                        st.rerun()
                else:
                    st.warning("Username and password are required.")

    users = fetch_all_pages("users/")
    if users:
        for u in users:
            with st.container(border=True):
                col1, col2, col3 = st.columns([3, 6, 2])
                col1.subheader(u["username"])
                user_roles = ", ".join(r["name"] for r in u.get("roles", []))
                col2.write(f"**Email:** {u.get('email') or '—'}")
                col2.write(f"**Roles:** {user_roles or 'None'}")

                if col3.button("🗑️ Delete", key=f"del_user_{u['id']}"):
                    if api_delete(f"users/{u['id']}/"):
                        st.success(f"Deleted user **{u['username']}**")
                        st.rerun()

                with col2.expander("Manage Roles"):
                    current_role_names = [r["name"] for r in u.get("roles", [])]
                    new_role_names = st.multiselect(
                        "Roles",
                        options=list(role_options.keys()),
                        default=current_role_names,
                        key=f"edit_user_roles_{u['id']}",
                    )
                    if st.button("Save Roles", key=f"save_user_roles_{u['id']}"):
                        new_ids = [role_options[r] for r in new_role_names]
                        result = api_post(
                            f"users/{u['id']}/assign-roles/",
                            {"role_ids": new_ids},
                        )
                        if result:
                            st.success("Roles updated!")
                            st.rerun()

                with col2.expander("View Effective Permissions"):
                    perms_data = api_get(f"users/{u['id']}/permissions/")
                    if perms_data:
                        for ep in perms_data:
                            st.write(f"• `{ep['name']}`")
                    else:
                        st.write("No permissions.")
    else:
        st.info("No users yet. Create one above.")


with tab_check:
    st.header("Check User Permission")
    st.write("Verify whether a specific user has a particular permission.")

    all_users = fetch_all_pages("users/")
    all_perms_check = fetch_all_pages("permissions/")

    user_map = {f"{u['username']} (id={u['id']})": u["id"] for u in all_users}
    perm_codenames = [p["name"] for p in all_perms_check]

    if not user_map:
        st.info("Create at least one user first.")
    elif not perm_codenames:
        st.info("Create at least one permission first.")
    else:
        col_a, col_b = st.columns(2)
        selected_user = col_a.selectbox("Select User", options=list(user_map.keys()))
        selected_perm = col_b.selectbox("Select Permission", options=perm_codenames)

        if st.button("Check Permission", type="primary"):
            user_id = user_map[selected_user]
            result = api_get(
                "check-permission/",
                params={"user_id": user_id, "permission_name": selected_perm},
            )
            if result:
                has = result["has_permission"]
                if has:
                    st.success(
                        f" **{selected_user}** HAS permission `{selected_perm}`"
                    )
                else:
                    st.error(
                        f" **{selected_user}** does NOT have permission `{selected_perm}`"
                    )
