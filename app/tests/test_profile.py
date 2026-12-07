"""Self-service profile updates for local login users."""

import io

from PIL import Image
from werkzeug.security import check_password_hash

from app.extensions import db
from app.models import User
from app.tests.conftest import _make_user


def _image_bytes(size=(1200, 600), image_format="PNG"):
    output = io.BytesIO()
    Image.new("RGB", size, (30, 90, 150)).save(output, format=image_format)
    return output.getvalue()


def test_local_user_updates_own_profile(helper_client, helper_user):
    response = helper_client.put(
        "/api/auth/me",
        json={
            "username": "helper.updated",
            "vorname": "Hannah",
            "nachname": "Beispiel",
            "email": "hannah@example.org",
        },
    )

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["id"] == helper_user.id
    assert data["username"] == "helper.updated"
    assert data["vorname"] == "Hannah"
    assert data["nachname"] == "Beispiel"
    assert data["email"] == "hannah@example.org"
    assert data["is_admin"] is False
    assert data["is_active"] is True
    assert db.session.get(User, helper_user.id).username == "helper.updated"


def test_local_user_changes_password_with_current_password(helper_client, helper_user):
    assert (
        helper_client.put(
            "/api/auth/me",
            json={"password": "new-secret-password"},
        ).status_code
        == 400
    )
    assert (
        helper_client.put(
            "/api/auth/me",
            json={"password": "new-secret-password", "current_password": "wrong"},
        ).status_code
        == 400
    )

    response = helper_client.put(
        "/api/auth/me",
        json={"password": "new-secret-password", "current_password": "secret"},
    )

    assert response.status_code == 200
    assert check_password_hash(helper_user.password_hash, "new-secret-password")


def test_profile_rejects_duplicate_identity_and_privileged_fields(helper_client):
    other = _make_user("existing")

    duplicate = helper_client.put("/api/auth/me", json={"username": other.username})
    privileged = helper_client.put("/api/auth/me", json={"is_admin": True})

    assert duplicate.status_code == 409
    assert privileged.status_code == 400


def test_oidc_managed_profile_cannot_be_updated(helper_client, helper_user, monkeypatch):
    monkeypatch.setattr("app.auth.routes.oidc_enabled", lambda: True)

    response = helper_client.put("/api/auth/me", json={"vorname": "Changed"})

    assert response.status_code == 403
    assert db.session.get(User, helper_user.id).vorname == "Helfer"


def test_user_can_upload_replace_and_delete_own_avatar(helper_client, helper_user, app):
    upload = helper_client.post(
        "/api/auth/me/avatar",
        data={"file": (io.BytesIO(_image_bytes()), "portrait.png", "image/png")},
        content_type="multipart/form-data",
    )

    assert upload.status_code == 200
    first_url = upload.get_json()["data"]["avatar_url"]
    assert first_url.startswith(f"/api/users/{helper_user.id}/avatar?v=")

    avatar = helper_client.get(first_url)
    assert avatar.status_code == 200
    assert avatar.mimetype == "image/png"
    with Image.open(io.BytesIO(avatar.data)) as image:
        assert image.size == (512, 512)

    first_filename = helper_user.avatar_filename
    replacement = helper_client.post(
        "/api/auth/me/avatar",
        data={"file": (io.BytesIO(_image_bytes((800, 1200), "JPEG")), "new.jpg", "image/jpeg")},
        content_type="multipart/form-data",
    )
    assert replacement.status_code == 200
    assert replacement.get_json()["data"]["avatar_url"] != first_url
    assert helper_user.avatar_filename != first_filename
    assert not (app.config["DATA_DIR"] / "avatars" / first_filename).exists()

    removed = helper_client.delete("/api/auth/me/avatar")
    assert removed.status_code == 200
    assert removed.get_json()["data"]["avatar_url"] is None
    assert helper_client.get(first_url).status_code == 404
    assert helper_user.avatar_filename is None


def test_avatar_upload_rejects_invalid_and_oversized_images(helper_client, helper_user):
    invalid = helper_client.post(
        "/api/auth/me/avatar",
        data={"file": (io.BytesIO(b"<script>alert(1)</script>"), "avatar.png", "image/png")},
        content_type="multipart/form-data",
    )
    missing = helper_client.post("/api/auth/me/avatar", data={})
    oversized = helper_client.post(
        "/api/auth/me/avatar",
        data={"file": (io.BytesIO(b"x" * (5 * 1024 * 1024 + 1)), "huge.png", "image/png")},
        content_type="multipart/form-data",
    )

    assert invalid.status_code == 400
    assert missing.status_code == 400
    assert oversized.status_code == 400
    assert helper_user.avatar_filename is None


def test_avatar_upload_rejects_images_with_too_many_pixels(helper_client, helper_user):
    # Uniform 48 MP PNG: tiny file, but decoding it would take ~190 MB as RGBA
    response = helper_client.post(
        "/api/auth/me/avatar",
        data={"file": (io.BytesIO(_image_bytes(size=(8000, 6000))), "big.png", "image/png")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert helper_user.avatar_filename is None


def test_avatar_with_invalid_stored_filename_is_not_found(helper_client, helper_user):
    helper_user.avatar_filename = "../escape.png"
    db.session.commit()

    assert helper_client.get(f"/api/users/{helper_user.id}/avatar").status_code == 404


def test_avatar_visibility_requires_login_and_avatar_belongs_to_current_user(
    app, helper_user, helper_client
):
    anonymous_client = app.test_client()
    assert anonymous_client.get(f"/api/users/{helper_user.id}/avatar").status_code == 401

    uploaded = helper_client.post(
        "/api/auth/me/avatar",
        data={"file": (io.BytesIO(_image_bytes()), "avatar.png", "image/png")},
        content_type="multipart/form-data",
    )
    other = _make_user("andere")

    assert uploaded.status_code == 200
    assert helper_client.get(f"/api/users/{other.id}/avatar").status_code == 404
    assert helper_client.get(f"/api/users/{helper_user.id}/avatar").status_code == 200


def test_oidc_user_can_manage_avatar_even_when_profile_is_managed(
    helper_client, helper_user, monkeypatch
):
    monkeypatch.setattr("app.auth.routes.oidc_enabled", lambda: True)

    response = helper_client.post(
        "/api/auth/me/avatar",
        data={"file": (io.BytesIO(_image_bytes()), "avatar.png", "image/png")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert helper_user.avatar_filename is not None
