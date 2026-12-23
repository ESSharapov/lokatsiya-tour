import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.roles import ROLE_TABS, ROLES, ROLE_TOURISM

@pytest.mark.parametrize('role', ROLES)
def test_role_registration_and_navigation(role):
    with TestClient(app) as client:
        assert client.get('/api/navigation').status_code == 401
        email = f'role-{ROLES.index(role)}@example.org'
        registration = client.post('/api/auth/register', json={'role': role, 'email': email, 'password': 'p'})
        assert registration.status_code == 201, registration.text
        assert registration.json()['role'] == role
        assert client.post('/api/auth/login', json={'email': email, 'password': 'p'}).status_code == 200
        response = client.get('/api/navigation')
        assert response.status_code == 200
        assert response.json() == {'role': role, 'tabs': ROLE_TABS[role]}
        assert client.get('/api/auth/me').json()['role'] == role
        assert client.post('/api/auth/logout').status_code == 204
        assert client.get('/api/navigation').status_code == 401


def test_unknown_role_is_rejected():
    with TestClient(app) as client:
        assert client.post('/api/auth/register', json={
            'role': 'Администратор', 'email': 'unrecognized@example.org', 'password': 'p'
        }).status_code == 422


def test_role_specific_tabs_are_unique_and_existing_view_kept():
    for role, tabs in ROLE_TABS.items():
        ids = [tab['id'] for tab in tabs]
        assert len(ids) == len(set(ids))
        assert all(tab['label'] for tab in tabs)
    assert ROLE_TABS[ROLE_TOURISM][0]['view'] == 'objects'
    assert ROLE_TABS[ROLE_TOURISM][0]['label'] == 'Обзор области'
